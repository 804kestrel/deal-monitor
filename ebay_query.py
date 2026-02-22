#!/home/linuxbrew/.linuxbrew/bin/python3
"""
eBay Query Tool — interactive search + analysis.
Ask questions about current listings (no caching, live results).

Usage:
  ./ebay_query.py search "RTX 6000 Blackwell" 7500
  ./ebay_query.py cheapest "RTX 6000 Blackwell" 7500
  ./ebay_query.py best "RTX 6000 Blackwell" 7500 --min-feedback 500
  ./ebay_query.py list "RTX 6000 Blackwell" 7500 --sort price --limit 10
  ./ebay_query.py stats "RTX 6000 Blackwell"
"""
import subprocess
import json
import sys
import os
from pathlib import Path
from datetime import datetime

WORKSPACE = Path.home() / '.openclaw' / 'workspace'
os.chdir(WORKSPACE)

def run_ebay_search(query, limit=50):
    """Execute eBay search via ebay_browse.sh."""
    try:
        result = subprocess.run(
            ['bash', 'ebay_browse.sh', 'search', query, str(limit), '0', '--country=US'],
            capture_output=True,
            text=True,
            timeout=30
        )
        if result.returncode != 0:
            print(f"Search error: {result.stderr}", file=sys.stderr)
            return None
        return json.loads(result.stdout)
    except subprocess.TimeoutExpired:
        print("Search timed out (30s)", file=sys.stderr)
        return None
    except json.JSONDecodeError as e:
        print(f"Invalid JSON response: {e}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"Search failed: {e}", file=sys.stderr)
        return None

def normalize_deal(item):
    """Extract deal info from eBay item."""
    try:
        price = float(item.get('price', {}).get('value', 0))
        shipping = 0
        if item.get('shippingOptions') and len(item['shippingOptions']) > 0:
            shipping = float(item['shippingOptions'][0].get('shippingCost', {}).get('value', 0))
        
        return {
            'itemId': item.get('itemId', item.get('legacyItemId', 'N/A')),
            'title': item.get('title', 'N/A'),
            'price': price,
            'shipping': shipping,
            'totalPrice': price + shipping,
            'currency': item.get('price', {}).get('currency', 'USD'),
            'seller': item.get('seller', {}).get('username', 'Unknown'),
            'feedback': item.get('seller', {}).get('feedbackScore', 0),
            'feedbackPct': item.get('seller', {}).get('feedbackPercentage', 0),
            'condition': item.get('condition', 'Unknown'),
            'url': item.get('itemWebUrl', ''),
        }
    except Exception as e:
        print(f"Failed to parse item: {e}", file=sys.stderr)
        return None

def filter_deals(deals, max_price=None, min_feedback=100, exclude_parts=True):
    """Apply quality filters."""
    filtered = []
    for deal in deals:
        # Price filter
        if max_price and deal['totalPrice'] > max_price:
            continue
        
        # Feedback filter
        if deal['feedback'] > 0 and deal['feedback'] < min_feedback:
            continue
        
        # Exclude parts/broken
        if exclude_parts:
            title_lower = deal['title'].lower()
            if any(x in title_lower for x in ['for parts', 'broken', 'as is', 'not working']):
                continue
        
        filtered.append(deal)
    
    return filtered

def cmd_cheapest(query, max_price, **kwargs):
    """Find cheapest deal."""
    min_feedback = kwargs.get('min_feedback', 100)
    results = run_ebay_search(query, limit=100)
    
    if not results or 'itemSummaries' not in results:
        print("No results found", file=sys.stderr)
        return
    
    deals = [normalize_deal(item) for item in results['itemSummaries']]
    deals = [d for d in deals if d is not None]
    filtered = filter_deals(deals, max_price=max_price, min_feedback=min_feedback)
    
    if not filtered:
        print("No deals match criteria (price, feedback, condition)", file=sys.stderr)
        return
    
    # Sort by price
    filtered.sort(key=lambda x: x['totalPrice'])
    cheapest = filtered[0]
    
    print(f"\n💰 CHEAPEST: {cheapest['title']}")
    print(f"   Price: ${cheapest['price']:.2f} + ${cheapest['shipping']:.2f} shipping = ${cheapest['totalPrice']:.2f}")
    print(f"   Seller: {cheapest['seller']} ({cheapest['feedback']} feedback)")
    print(f"   Condition: {cheapest['condition']}")
    print(f"   Link: {cheapest['url']}\n")

def cmd_best(query, max_price, **kwargs):
    """Find best deal by value (price + feedback ratio)."""
    min_feedback = kwargs.get('min_feedback', 500)
    results = run_ebay_search(query, limit=100)
    
    if not results or 'itemSummaries' not in results:
        print("No results found", file=sys.stderr)
        return
    
    deals = [normalize_deal(item) for item in results['itemSummaries']]
    deals = [d for d in deals if d is not None]
    filtered = filter_deals(deals, max_price=max_price, min_feedback=min_feedback)
    
    if not filtered:
        print("No deals match criteria", file=sys.stderr)
        return
    
    # Score by: low price + high feedback
    for d in filtered:
        d['score'] = d['totalPrice'] - (d['feedback'] / 100)
    
    filtered.sort(key=lambda x: x['score'])
    best = filtered[0]
    
    print(f"\n⭐ BEST VALUE: {best['title']}")
    print(f"   Price: ${best['price']:.2f} + ${best['shipping']:.2f} = ${best['totalPrice']:.2f}")
    print(f"   Seller: {best['seller']} ({best['feedback']} feedback, {best['feedbackPct']}%)")
    print(f"   Condition: {best['condition']}")
    print(f"   Value Score: {best['score']:.2f}")
    print(f"   Link: {best['url']}\n")

def cmd_list(query, max_price, **kwargs):
    """List all deals matching criteria."""
    min_feedback = kwargs.get('min_feedback', 100)
    limit = kwargs.get('limit', 20)
    sort = kwargs.get('sort', 'price')
    
    results = run_ebay_search(query, limit=100)
    
    if not results or 'itemSummaries' not in results:
        print("No results found", file=sys.stderr)
        return
    
    deals = [normalize_deal(item) for item in results['itemSummaries']]
    deals = [d for d in deals if d is not None]
    filtered = filter_deals(deals, max_price=max_price, min_feedback=min_feedback)
    
    if not filtered:
        print("No deals match criteria", file=sys.stderr)
        return
    
    # Sort
    if sort == 'price':
        filtered.sort(key=lambda x: x['totalPrice'])
    elif sort == 'feedback':
        filtered.sort(key=lambda x: -x['feedback'])
    elif sort == 'condition':
        filtered.sort(key=lambda x: x['condition'])
    
    filtered = filtered[:limit]
    
    print(f"\n📋 FOUND {len(filtered)} DEALS (top {limit}):\n")
    for i, deal in enumerate(filtered, 1):
        print(f"{i}. {deal['title'][:70]}")
        print(f"   💰 ${deal['totalPrice']:.2f} | ⭐ {deal['feedback']} | {deal['condition']} | {deal['seller']}")
        print(f"   🔗 {deal['url']}\n")

def cmd_stats(query, **kwargs):
    """Show statistics for search results."""
    results = run_ebay_search(query, limit=100)
    
    if not results or 'itemSummaries' not in results:
        print("No results found", file=sys.stderr)
        return
    
    deals = [normalize_deal(item) for item in results['itemSummaries']]
    deals = [d for d in deals if d is not None]
    
    if not deals:
        print("No deals found", file=sys.stderr)
        return
    
    prices = [d['totalPrice'] for d in deals]
    feedbacks = [d['feedback'] for d in deals if d['feedback'] > 0]
    
    print(f"\n📊 STATS FOR '{query}':\n")
    print(f"Total listings: {len(deals)}")
    print(f"Price range: ${min(prices):.2f} - ${max(prices):.2f}")
    print(f"Average price: ${sum(prices) / len(prices):.2f}")
    print(f"Median price: ${sorted(prices)[len(prices)//2]:.2f}")
    if feedbacks:
        print(f"Avg seller feedback: {sum(feedbacks) / len(feedbacks):.0f}")
    
    # Breakdown by condition
    conditions = {}
    for d in deals:
        c = d['condition']
        if c not in conditions:
            conditions[c] = 0
        conditions[c] += 1
    
    print(f"\nBy condition:")
    for cond, count in sorted(conditions.items()):
        pct = (count / len(deals)) * 100
        print(f"  {cond}: {count} ({pct:.0f}%)")
    print()

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    # Parse args
    if cmd == 'cheapest' and len(sys.argv) >= 4:
        query = sys.argv[2]
        max_price = float(sys.argv[3])
        kwargs = {}
        if '--min-feedback' in sys.argv:
            idx = sys.argv.index('--min-feedback')
            kwargs['min_feedback'] = int(sys.argv[idx + 1])
        cmd_cheapest(query, max_price, **kwargs)
    
    elif cmd == 'best' and len(sys.argv) >= 4:
        query = sys.argv[2]
        max_price = float(sys.argv[3])
        kwargs = {'min_feedback': 500}
        if '--min-feedback' in sys.argv:
            idx = sys.argv.index('--min-feedback')
            kwargs['min_feedback'] = int(sys.argv[idx + 1])
        cmd_best(query, max_price, **kwargs)
    
    elif cmd == 'list' and len(sys.argv) >= 4:
        query = sys.argv[2]
        max_price = float(sys.argv[3])
        kwargs = {'sort': 'price', 'limit': 20}
        if '--sort' in sys.argv:
            idx = sys.argv.index('--sort')
            kwargs['sort'] = sys.argv[idx + 1]
        if '--limit' in sys.argv:
            idx = sys.argv.index('--limit')
            kwargs['limit'] = int(sys.argv[idx + 1])
        if '--min-feedback' in sys.argv:
            idx = sys.argv.index('--min-feedback')
            kwargs['min_feedback'] = int(sys.argv[idx + 1])
        cmd_list(query, max_price, **kwargs)
    
    elif cmd == 'stats' and len(sys.argv) >= 3:
        query = sys.argv[2]
        cmd_stats(query)
    
    elif cmd == 'search' and len(sys.argv) >= 3:
        query = sys.argv[2]
        limit = int(sys.argv[3]) if len(sys.argv) > 3 else 50
        results = run_ebay_search(query, limit)
        print(json.dumps(results, indent=2))
    
    else:
        print("Unknown command or missing args", file=sys.stderr)
        print(__doc__)
        sys.exit(1)

if __name__ == '__main__':
    main()
