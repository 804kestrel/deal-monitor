#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Best Buy Query Tool — official API integration.
Search Best Buy products by query, SKU, or category.

Usage:
  ./bestbuy_query.py search "RTX 6000" 7500 --limit 20 --sort price
  ./bestbuy_query.py cheapest "RTX 6000" 7500
  ./bestbuy_query.py sku 6418456  # Exact product by SKU
  ./bestbuy_query.py stats "RTX 6000" 7500
"""
import sys
import os
import json
import argparse
from pathlib import Path
from datetime import datetime

try:
    import requests
except ImportError:
    print("Error: requests not installed", file=sys.stderr)
    sys.exit(1)

# Load config
ENV_FILE = Path(__file__).parent / '.env'
API_KEY = None

if ENV_FILE.exists():
    try:
        for line in ENV_FILE.read_text().splitlines():
            if line.startswith('BESTBUY_API_KEY='):
                API_KEY = line.split('=', 1)[1].strip().strip('"').strip("'")
                break
    except Exception:
        pass

# Fallback to environment
if not API_KEY:
    API_KEY = os.environ.get('BESTBUY_API_KEY')

if not API_KEY:
    print("Error: BESTBUY_API_KEY not found in .env or environment", file=sys.stderr)
    sys.exit(1)

BASE_URL = 'https://api.bestbuy.com/v1'

def search(query, limit=20, sort='relevance', max_price=None):
    """Search Best Buy products."""
    # Build search query
    search_query = query
    if max_price:
        search_query += f" & price <= {max_price}"
    
    params = {
        'search': search_query,
        'apiKey': API_KEY,
        'format': 'json',
        'pageSize': min(limit, 100),  # API max 100
    }
    
    # Sorting
    if sort == 'price':
        params['sort'] = 'price.asc'
    elif sort == 'rating':
        params['sort'] = 'customerReviewAverage.desc'
    
    try:
        resp = requests.get(f'{BASE_URL}/products', params=params, timeout=10)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        print(f"API error: {e}", file=sys.stderr)
        return None

def cmd_search(query, max_price, **kwargs):
    """Search and display results."""
    limit = kwargs.get('limit', 20)
    sort = kwargs.get('sort', 'relevance')
    
    print(f"Searching Best Buy for '{query}'...", file=sys.stderr)
    
    data = search(query, limit=limit, sort=sort, max_price=max_price)
    if not data or 'products' not in data:
        print("No results found", file=sys.stderr)
        return
    
    products = data['products']
    if not products:
        print("No products match criteria", file=sys.stderr)
        return
    
    print(f"\n📋 Found {len(products)} products:\n")
    for i, p in enumerate(products[:limit], 1):
        title = p.get('name', 'N/A')[:70]
        price = p.get('salePrice', p.get('regularPrice', 0))
        rating = p.get('customerReviewAverage', 0)
        reviews = p.get('customerReviewCount', 0)
        sku = p.get('sku', 'N/A')
        url = p.get('url', '')
        
        print(f"{i}. {title}")
        print(f"   💰 ${price:.2f} | ⭐ {rating}/5 | 📝 {reviews} reviews")
        print(f"   SKU: {sku}")
        print(f"   🔗 {url}\n")

def cmd_cheapest(query, max_price, **kwargs):
    """Find cheapest product."""
    print(f"Searching for cheapest '{query}' under ${max_price}...", file=sys.stderr)
    
    data = search(query, limit=100, sort='price', max_price=max_price)
    if not data or 'products' not in data or not data['products']:
        print("No products match criteria", file=sys.stderr)
        return
    
    cheapest = data['products'][0]
    
    print(f"\n💰 CHEAPEST: {cheapest.get('name', 'N/A')}")
    print(f"   Price: ${cheapest.get('salePrice', cheapest.get('regularPrice', 0)):.2f}")
    print(f"   Rating: {cheapest.get('customerReviewAverage', 0)}/5 ({cheapest.get('customerReviewCount', 0)} reviews)")
    print(f"   SKU: {cheapest.get('sku', 'N/A')}")
    print(f"   🔗 {cheapest.get('url', 'N/A')}\n")

def cmd_sku(sku):
    """Get product by SKU."""
    print(f"Fetching SKU {sku}...", file=sys.stderr)
    
    params = {
        'apiKey': API_KEY,
        'format': 'json',
        'sku': sku
    }
    
    try:
        resp = requests.get(f'{BASE_URL}/products', params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        if not data.get('products'):
            print("Product not found", file=sys.stderr)
            return
        
        p = data['products'][0]
        print(f"\n📦 PRODUCT: {p.get('name', 'N/A')}")
        print(f"   SKU: {p.get('sku', 'N/A')}")
        print(f"   Price: ${p.get('salePrice', p.get('regularPrice', 0)):.2f}")
        print(f"   Rating: {p.get('customerReviewAverage', 0)}/5 ({p.get('customerReviewCount', 0)} reviews)")
        print(f"   In Stock: {p.get('inStockOnline', 'Unknown')}")
        print(f"   🔗 {p.get('url', 'N/A')}\n")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)

def cmd_stats(query, **kwargs):
    """Show price statistics."""
    max_price = kwargs.get('max_price')
    
    print(f"Gathering stats for '{query}'...", file=sys.stderr)
    
    data = search(query, limit=100, max_price=max_price)
    if not data or 'products' not in data:
        print("No results found", file=sys.stderr)
        return
    
    products = data['products']
    if not products:
        print("No products found", file=sys.stderr)
        return
    
    prices = [p.get('salePrice', p.get('regularPrice', 0)) for p in products if p.get('salePrice') or p.get('regularPrice')]
    ratings = [p.get('customerReviewAverage', 0) for p in products if p.get('customerReviewAverage')]
    
    print(f"\n📊 STATS FOR '{query}':\n")
    print(f"Total listings: {len(products)}")
    if prices:
        print(f"Price range: ${min(prices):.2f} - ${max(prices):.2f}")
        print(f"Average: ${sum(prices) / len(prices):.2f}")
        print(f"Median: ${sorted(prices)[len(prices)//2]:.2f}")
    if ratings:
        print(f"Average rating: {sum(ratings) / len(ratings):.2f}/5")
    print()

def main():
    parser = argparse.ArgumentParser(description='Best Buy product search')
    subparsers = parser.add_subparsers(dest='cmd', help='Command')
    
    # Search
    search_parser = subparsers.add_parser('search')
    search_parser.add_argument('query')
    search_parser.add_argument('max_price', type=float)
    search_parser.add_argument('--limit', type=int, default=20)
    search_parser.add_argument('--sort', choices=['relevance', 'price', 'rating'], default='relevance')
    
    # Cheapest
    cheap_parser = subparsers.add_parser('cheapest')
    cheap_parser.add_argument('query')
    cheap_parser.add_argument('max_price', type=float)
    
    # SKU
    sku_parser = subparsers.add_parser('sku')
    sku_parser.add_argument('sku', type=int)
    
    # Stats
    stats_parser = subparsers.add_parser('stats')
    stats_parser.add_argument('query')
    stats_parser.add_argument('max_price', type=float, nargs='?', default=None)
    
    args = parser.parse_args()
    
    if args.cmd == 'search':
        cmd_search(args.query, args.max_price, limit=args.limit, sort=args.sort)
    elif args.cmd == 'cheapest':
        cmd_cheapest(args.query, args.max_price)
    elif args.cmd == 'sku':
        cmd_sku(args.sku)
    elif args.cmd == 'stats':
        cmd_stats(args.query, max_price=args.max_price)
    else:
        print(__doc__)

if __name__ == '__main__':
    main()
