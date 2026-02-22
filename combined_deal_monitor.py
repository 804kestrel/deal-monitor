#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Combined Deal Monitor — eBay (fresh) + Amazon (hourly cache) + Best Buy + Walmart + Microcenter
Runs in two modes:
  1. SCHEDULED (8am & 8pm ET): Always send report (even if no deals)
  2. HOURLY (9am-11pm ET): Only alert if deals found

Usage:
  # Scheduled runs (8am & 8pm) — always report
  ./combined_deal_monitor.py --mode scheduled \
    --ebay-query "RTX 6000 Blackwell" --ebay-price 7500 \
    --amazon-query "RTX 6000" --amazon-price 10000 \
    --bestbuy-query "RTX 6000" --bestbuy-price 8000 \
    --walmart-query "RTX 6000" --walmart-price 10000 \
    --microcenter-query "RTX 6000" --microcenter-price 12000

  # Hourly runs — only alert if deals found
  ./combined_deal_monitor.py --mode hourly --ebay-only \
    --ebay-query "RTX 6000 Blackwell" --ebay-price 7500
"""
import sys
import json
import os
import subprocess
from pathlib import Path
from datetime import datetime, timedelta
import argparse

try:
    from deal_cleaner import clean_product, clean_deal_list
except ImportError:
    def clean_product(p, platform='generic'):
        return p
    def clean_deal_list(products, platform='generic'):
        return products

WORKSPACE = Path.home() / '.openclaw' / 'workspace'
CACHE_DIR = WORKSPACE / 'amazon_scrape_cache'
PROJECT_DIR = Path(__file__).parent
os.chdir(PROJECT_DIR)

def get_ebay_results(query, max_price):
    """Call eBay query tool for fresh results."""
    try:
        result = subprocess.run(
            [sys.executable, str(PROJECT_DIR / 'ebay_query.py'), 'cheapest', query, str(max_price)],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            output = result.stdout.strip()
            # Parse for deal count/info
            deals = _parse_ebay_output(output)
            return {
                'platform': 'eBay',
                'query': query,
                'deals': deals,
                'raw_output': output,
                'success': True
            }
    except Exception as e:
        print(f"eBay query failed: {e}", file=sys.stderr)
    
    return {'platform': 'eBay', 'success': False, 'deals': []}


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
                if not isinstance(data, list):
                    data = [data]
                # Clean on load
                data = clean_deal_list(data, 'amazon')
                results.extend(data)
                print(f"Loaded {len(data)} products from {cache_file.name}", file=sys.stderr)
            except Exception as e:
                print(f"Failed to load {cache_file}: {e}", file=sys.stderr)
    
    return results


def get_bestbuy_results(query, max_price):
    """Call Best Buy query tool for fresh results."""
    try:
        result = subprocess.run(
            [sys.executable, str(PROJECT_DIR / 'bestbuy_query.py'), 'cheapest', query, str(max_price)],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            output = result.stdout.strip()
            deals = _parse_bestbuy_output(output)
            return {
                'platform': 'Best Buy',
                'query': query,
                'deals': deals,
                'raw_output': output,
                'success': True
            }
    except Exception as e:
        print(f"Best Buy query failed: {e}", file=sys.stderr)
    
    return {'platform': 'Best Buy', 'success': False, 'deals': []}


def get_walmart_results(query, max_price):
    """Call Walmart query tool for fresh results."""
    try:
        result = subprocess.run(
            [sys.executable, str(PROJECT_DIR / 'walmart_query.py'), 'cheapest', query, str(max_price)],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode == 0:
            output = result.stdout.strip()
            deals = _parse_walmart_output(output)
            return {
                'platform': 'Walmart',
                'query': query,
                'deals': deals,
                'raw_output': output,
                'success': True
            }
    except Exception as e:
        print(f"Walmart query failed: {e}", file=sys.stderr)
    
    return {'platform': 'Walmart', 'success': False, 'deals': []}


def get_microcenter_cache(hours=1):
    """Read Microcenter scrape cache from last N hours."""
    results = []
    now = datetime.now()
    
    microcenter_cache_dir = PROJECT_DIR / 'microcenter_scrape_cache'
    if not microcenter_cache_dir.exists():
        return results
    
    for i in range(hours):
        cache_time = now - timedelta(hours=i)
        cache_file = microcenter_cache_dir / f"{cache_time.strftime('%Y-%m-%d_%H')}.json"
        
        if cache_file.exists():
            try:
                data = json.loads(cache_file.read_text())
                if not isinstance(data, list):
                    data = [data]
                data = clean_deal_list(data, 'microcenter')
                results.extend(data)
                print(f"Loaded {len(data)} products from Microcenter {cache_file.name}", file=sys.stderr)
            except Exception as e:
                print(f"Failed to load Microcenter {cache_file}: {e}", file=sys.stderr)
    
    return results


def filter_products(products, max_price=None, min_rating=3.0):
    """Filter products by criteria."""
    filtered = []
    for p in products:
        if max_price and p.get('price', 0) > max_price:
            continue
        if p.get('rating') and p.get('rating', 0) < min_rating:
            continue
        filtered.append(p)
    
    # Dedup by SKU
    seen = set()
    deduped = []
    for p in filtered:
        sku = p.get('sku', '')
        if sku and sku not in seen:
            deduped.append(p)
            seen.add(sku)
    
    return deduped


def send_telegram(message):
    """Send alert via OpenClaw message tool."""
    try:
        subprocess.run(
            ['openclaw', 'message', '--action', 'send', '--target', 'telegram', '--message', message],
            capture_output=True,
            timeout=10
        )
        return True
    except Exception as e:
        print(f"Telegram send failed: {e}", file=sys.stderr)
        return False


def has_deals(*platform_results):
    """Check if any platform has deals."""
    for result in platform_results:
        if isinstance(result, dict) and result.get('deals'):
            return True
    return False


def format_report(mode, ebay_data, amazon_products, bestbuy_data, walmart_data, microcenter_products):
    """Format combined report for Telegram."""
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M %Z')
    
    if mode == 'scheduled':
        msg = f"📊 **GPU Deal Summary** — {timestamp}\n\n"
    else:
        msg = f"🎯 **GPU Deal Alert** — {timestamp}\n\n"
    
    deal_count = 0
    
    # eBay
    if ebay_data.get('success'):
        ebay_deals = ebay_data.get('deals', [])
        msg += f"📊 **eBay** ({len(ebay_deals)} deals)\n"
        if ebay_deals:
            for deal in ebay_deals[:2]:
                msg += f"  • {deal.get('title', 'N/A')[:50]}… — ${deal.get('price', 'N/A')}\n"
            deal_count += len(ebay_deals)
        else:
            msg += "  No deals found.\n"
        msg += "\n"
    else:
        msg += "⚠️ **eBay** — Search failed\n\n"
    
    # Amazon
    if amazon_products:
        msg += f"🛍️ **Amazon** ({len(amazon_products)} in cache)\n"
        for p in amazon_products[:2]:
            msg += f"  • {p.get('title', 'N/A')[:50]}… — ${p.get('price', 'N/A')}\n"
        deal_count += len(amazon_products)
        msg += "\n"
    elif mode == 'scheduled':
        msg += "🛍️ **Amazon** — No scrape data\n\n"
    
    # Best Buy
    if bestbuy_data.get('success'):
        bb_deals = bestbuy_data.get('deals', [])
        msg += f"🔵 **Best Buy** ({len(bb_deals)} deals)\n"
        if bb_deals:
            for deal in bb_deals[:2]:
                msg += f"  • {deal.get('title', 'N/A')[:50]}… — ${deal.get('price', 'N/A')}\n"
            deal_count += len(bb_deals)
        else:
            msg += "  No deals found.\n"
        msg += "\n"
    elif mode == 'scheduled':
        msg += "🔵 **Best Buy** — Skipped\n\n"
    
    # Walmart
    if walmart_data.get('success'):
        wm_deals = walmart_data.get('deals', [])
        msg += f"🟡 **Walmart** ({len(wm_deals)} deals)\n"
        if wm_deals:
            for deal in wm_deals[:2]:
                msg += f"  • {deal.get('title', 'N/A')[:50]}… — ${deal.get('price', 'N/A')}\n"
            deal_count += len(wm_deals)
        else:
            msg += "  No deals found.\n"
        msg += "\n"
    elif mode == 'scheduled':
        msg += "🟡 **Walmart** — Skipped\n\n"
    
    # Microcenter
    if microcenter_products:
        msg += f"🏪 **Microcenter** ({len(microcenter_products)} in cache)\n"
        for p in microcenter_products[:2]:
            msg += f"  • {p.get('title', 'N/A')[:50]}… — ${p.get('price', 'N/A')}\n"
        deal_count += len(microcenter_products)
        msg += "\n"
    elif mode == 'scheduled':
        msg += "🏪 **Microcenter** — No scrape data\n\n"
    
    if mode == 'scheduled':
        msg += f"**Total:** {deal_count} deals across all platforms"
    else:
        msg += f"✅ Found {deal_count} deals"
    
    return msg, deal_count


def _parse_ebay_output(output):
    """Extract deal info from eBay query output."""
    # Simple parsing: look for prices in output
    # Format: "Title ... - $PRICE"
    deals = []
    for line in output.split('\n'):
        if '$' in line:
            deals.append({'title': line.split('$')[0].strip(), 'price': line.split('$')[-1].strip()})
    return deals[:5]  # Limit to top 5


def _parse_bestbuy_output(output):
    """Extract deal info from Best Buy query output."""
    deals = []
    for line in output.split('\n'):
        if '$' in line:
            deals.append({'title': line.split('$')[0].strip(), 'price': line.split('$')[-1].strip()})
    return deals[:5]


def _parse_walmart_output(output):
    """Extract deal info from Walmart query output."""
    deals = []
    for line in output.split('\n'):
        if '$' in line:
            deals.append({'title': line.split('$')[0].strip(), 'price': line.split('$')[-1].strip()})
    return deals[:5]


def main():
    parser = argparse.ArgumentParser(description='Combined GPU deal monitor (8am/8pm summary or hourly alert)')
    parser.add_argument('--mode', choices=['scheduled', 'hourly'], default='hourly',
                        help='scheduled=8am/8pm (always send), hourly=deals-only')
    parser.add_argument('--ebay-only', action='store_true', help='Only check eBay (for hourly runs)')
    parser.add_argument('--ebay-query', help='eBay search query')
    parser.add_argument('--ebay-price', type=float, help='eBay max price')
    parser.add_argument('--amazon-query', help='Amazon search query')
    parser.add_argument('--amazon-price', type=float, help='Amazon max price filter')
    parser.add_argument('--bestbuy-query', help='Best Buy search query')
    parser.add_argument('--bestbuy-price', type=float, help='Best Buy max price')
    parser.add_argument('--walmart-query', help='Walmart search query')
    parser.add_argument('--walmart-price', type=float, help='Walmart max price')
    parser.add_argument('--microcenter-query', help='Microcenter search query')
    parser.add_argument('--microcenter-price', type=float, help='Microcenter max price')
    parser.add_argument('--min-rating', type=float, default=3.0, help='Min product rating')
    
    args = parser.parse_args()
    
    print(f"[{datetime.now().isoformat()}] Deal monitor starting (mode: {args.mode})", file=sys.stderr)
    
    ebay_data = {}
    amazon_products = []
    bestbuy_data = {}
    walmart_data = {}
    microcenter_products = []
    
    # eBay (always)
    if args.ebay_query:
        ebay_data = get_ebay_results(args.ebay_query, args.ebay_price)
    
    # Other platforms (only for scheduled mode)
    if args.mode == 'scheduled':
        if args.amazon_query:
            amazon_products = get_amazon_cache(hours=1)
            if args.amazon_price:
                amazon_products = filter_products(amazon_products, max_price=args.amazon_price, min_rating=args.min_rating)
        
        if args.bestbuy_query:
            bestbuy_data = get_bestbuy_results(args.bestbuy_query, args.bestbuy_price)
        
        if args.walmart_query:
            walmart_data = get_walmart_results(args.walmart_query, args.walmart_price)
        
        if args.microcenter_query:
            microcenter_products = get_microcenter_cache(hours=1)
            if args.microcenter_price:
                microcenter_products = filter_products(microcenter_products, max_price=args.microcenter_price, min_rating=args.min_rating)
    
    # Format report
    report, deal_count = format_report(args.mode, ebay_data, amazon_products, bestbuy_data, walmart_data, microcenter_products)
    
    print(f"\n{report}\n", file=sys.stderr)
    
    # Send decision
    should_send = False
    if args.mode == 'scheduled':
        should_send = True  # Always send at 8am/8pm
    elif args.mode == 'hourly' and deal_count > 0:
        should_send = True  # Only send hourly if deals found
    
    if should_send:
        if send_telegram(report):
            print(f"[{datetime.now().isoformat()}] Report sent to Telegram", file=sys.stderr)
        else:
            print(f"[{datetime.now().isoformat()}] Telegram send failed", file=sys.stderr)
    else:
        print(f"[{datetime.now().isoformat()}] No deals found; skipping Telegram alert", file=sys.stderr)
    
    # Return JSON summary
    summary = {
        'timestamp': datetime.now().isoformat(),
        'mode': args.mode,
        'deal_count': deal_count,
        'sent': should_send
    }
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
