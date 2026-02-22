#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Combined Deal Monitor — eBay (fresh) + Amazon (hourly cache)
Runs hourly: calls eBay API, processes Amazon scrape cache, reports results.

Usage:
  ./combined_deal_monitor.py --ebay-query "RTX 6000 Blackwell" --ebay-price 7500 \
    --amazon-query "RTX 6000" --amazon-price 10000
"""
import sys
import json
import os
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
import argparse

WORKSPACE = Path.home() / '.openclaw' / 'workspace'
CACHE_DIR = WORKSPACE / 'amazon_scrape_cache'
os.chdir(WORKSPACE)

def get_ebay_results(query, max_price):
    """Call eBay query tool for fresh results."""
    try:
        result = subprocess.run(
            [sys.executable, str(WORKSPACE / 'ebay_query.py'), 'cheapest', query, str(max_price)],
            capture_output=True,
            text=True,
            timeout=30
        )
        # Parse output to extract deal info
        if result.returncode == 0:
            # Output is human-readable; we'll extract key details
            return {
                'platform': 'eBay',
                'query': query,
                'raw_output': result.stdout,
                'success': True
            }
    except Exception as e:
        print(f"eBay query failed: {e}", file=sys.stderr)
    
    return {'platform': 'eBay', 'success': False}

def get_amazon_cache(hours=1):
    """Read Amazon scrape cache from last N hours."""
    results = []
    now = datetime.now()
    
    for i in range(hours):
        cache_time = now - timedelta(hours=i)
        cache_file = CACHE_DIR / f"{cache_time.strftime('%Y-%m-%d_%H')}.json"
        
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text())
                results.extend(data)
                print(f"Loaded {len(data)} products from {cache_file.name}", file=sys.stderr)
            except Exception as e:
                print(f"Failed to load {cache_file}: {e}", file=sys.stderr)
    
    return results

def filter_amazon(products, max_price=None, min_rating=3.0):
    """Filter Amazon products by criteria."""
    filtered = []
    for p in products:
        if max_price and p.get('price', 0) > max_price:
            continue
        if p.get('rating', 0) < min_rating:
            continue
        filtered.append(p)
    
    # Dedup by ASIN
    seen = set()
    deduped = []
    for p in filtered:
        if p['asin'] not in seen:
            deduped.append(p)
            seen.add(p['asin'])
    
    return deduped

def send_telegram(message):
    """Send alert via OpenClaw message tool."""
    try:
        subprocess.run(
            ['openclaw', 'message', '--channel', 'telegram', '--message', message],
            capture_output=True,
            timeout=10
        )
        return True
    except Exception as e:
        print(f"Telegram send failed: {e}", file=sys.stderr)
        return False

def format_report(ebay_data, amazon_products):
    """Format combined report for Telegram."""
    msg = "🎯 **Deal Report** — eBay + Amazon\n"
    msg += f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M %Z')}\n\n"
    
    # eBay section
    if ebay_data.get('success'):
        msg += "📊 **eBay (Fresh Search)**\n"
        msg += ebay_data.get('raw_output', 'No data').split('\n')[0][:200] + "\n\n"
    else:
        msg += "⚠️ eBay search failed\n\n"
    
    # Amazon section
    if amazon_products:
        msg += f"🛍️ **Amazon (Last Hour Scrape)** — {len(amazon_products)} products\n"
        for p in amazon_products[:3]:  # Top 3
            msg += f"  • {p['title'][:60]}... — ${p['price']:.2f} ({p['query']})\n"
        msg += f"\nFull cache: {len(amazon_products)} unique items\n"
    else:
        msg += "🛍️ Amazon: No scrapes yet\n"
    
    msg += "\n✅ Scan complete"
    return msg

def main():
    parser = argparse.ArgumentParser(description='Combined eBay + Amazon deal monitor')
    parser.add_argument('--ebay-query', help='eBay search query')
    parser.add_argument('--ebay-price', type=float, help='eBay max price')
    parser.add_argument('--amazon-price', type=float, help='Amazon max price filter')
    parser.add_argument('--min-rating', type=float, default=3.0, help='Min Amazon rating')
    
    args = parser.parse_args()
    
    print(f"[{datetime.now().isoformat()}] Combined monitor starting", file=sys.stderr)
    
    # Get fresh eBay results
    ebay_data = {}
    if args.ebay_query:
        ebay_data = get_ebay_results(args.ebay_query, args.ebay_price)
    
    # Get Amazon cache from last hour
    amazon_products = get_amazon_cache(hours=1)
    if args.amazon_price:
        amazon_products = filter_amazon(amazon_products, max_price=args.amazon_price, min_rating=args.min_rating)
    
    # Format and send report
    report = format_report(ebay_data, amazon_products)
    
    print(f"\n{report}\n", file=sys.stderr)
    
    # Send via Telegram
    if send_telegram(report):
        print(f"[{datetime.now().isoformat()}] Report sent to Telegram", file=sys.stderr)
    
    # Return JSON summary
    summary = {
        'timestamp': datetime.now().isoformat(),
        'ebay_success': ebay_data.get('success', False),
        'amazon_count': len(amazon_products),
        'report_sent': True
    }
    print(json.dumps(summary))

if __name__ == '__main__':
    main()
