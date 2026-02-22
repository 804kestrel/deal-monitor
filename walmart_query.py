#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Walmart Query Tool — official API integration.
Search Walmart products by query.

Usage:
  ./walmart_query.py search "RTX 6000" 10000 --limit 20 --sort price
  ./walmart_query.py cheapest "RTX 6000" 10000
  ./walmart_query.py stats "RTX 6000"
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
            if line.startswith('WALMART_API_KEY='):
                API_KEY = line.split('=', 1)[1].strip().strip('"').strip("'")
                break
    except Exception:
        pass

# Fallback to environment
if not API_KEY:
    API_KEY = os.environ.get('WALMART_API_KEY')

if not API_KEY:
    print("Error: WALMART_API_KEY not found in .env or environment", file=sys.stderr)
    sys.exit(1)

BASE_URL = 'https://api.walmart.com/v1/search'

def search(query, limit=20, sort='relevance', max_price=None):
    """Search Walmart products."""
    params = {
        'query': query,
        'apiKey': API_KEY,
        'pageSize': min(limit, 100),
        'sort': sort or 'relevance',
    }
    
    try:
        resp = requests.get(BASE_URL, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        
        # Filter by price if specified
        if max_price and 'items' in data:
            data['items'] = [
                item for item in data['items']
                if item.get('salePrice', item.get('regularPrice', 0)) <= max_price
            ]
        
        return data
    except Exception as e:
        print(f"API error: {e}", file=sys.stderr)
        return None

def cmd_search(query, max_price, **kwargs):
    """Search and display results."""
    limit = kwargs.get('limit', 20)
    sort = kwargs.get('sort', 'relevance')
    
    print(f"Searching Walmart for '{query}'...", file=sys.stderr)
    
    data = search(query, limit=limit, sort=sort, max_price=max_price)
    if not data or 'items' not in data:
        print("No results found", file=sys.stderr)
        return
    
    items = data['items']
    if not items:
        print("No products match criteria", file=sys.stderr)
        return
    
    print(f"\n📋 Found {len(items)} products:\n")
    for i, item in enumerate(items[:limit], 1):
        name = item.get('name', 'N/A')[:70]
        price = item.get('salePrice', item.get('regularPrice', 0))
        rating = item.get('rating', 0)
        reviews = item.get('numReviews', 0)
        stock = "✅ In Stock" if item.get('inStock') else "❌ Out of Stock"
        url = item.get('url', '')
        
        print(f"{i}. {name}")
        print(f"   💰 ${price:.2f} | ⭐ {rating}/5 | 📝 {reviews} reviews | {stock}")
        print(f"   🔗 {url}\n")

def cmd_cheapest(query, max_price, **kwargs):
    """Find cheapest product."""
    print(f"Searching for cheapest '{query}' under ${max_price}...", file=sys.stderr)
    
    data = search(query, limit=100, sort='price', max_price=max_price)
    if not data or 'items' not in data or not data['items']:
        print("No products match criteria", file=sys.stderr)
        return
    
    cheapest = data['items'][0]
    
    print(f"\n💰 CHEAPEST: {cheapest.get('name', 'N/A')}")
    print(f"   Price: ${cheapest.get('salePrice', cheapest.get('regularPrice', 0)):.2f}")
    print(f"   Rating: {cheapest.get('rating', 0)}/5 ({cheapest.get('numReviews', 0)} reviews)")
    print(f"   Stock: {'✅ In Stock' if cheapest.get('inStock') else '❌ Out of Stock'}")
    print(f"   🔗 {cheapest.get('url', 'N/A')}\n")

def cmd_stats(query, **kwargs):
    """Show price statistics."""
    max_price = kwargs.get('max_price')
    
    print(f"Gathering stats for '{query}'...", file=sys.stderr)
    
    data = search(query, limit=100, sort='relevance', max_price=max_price)
    if not data or 'items' not in data:
        print("No results found", file=sys.stderr)
        return
    
    items = data['items']
    if not items:
        print("No products found", file=sys.stderr)
        return
    
    prices = [item.get('salePrice', item.get('regularPrice', 0)) for item in items]
    prices = [p for p in prices if p > 0]
    ratings = [item.get('rating', 0) for item in items if item.get('rating')]
    in_stock = sum(1 for item in items if item.get('inStock'))
    
    print(f"\n📊 STATS FOR '{query}':\n")
    print(f"Total listings: {len(items)}")
    print(f"In stock: {in_stock}/{len(items)}")
    if prices:
        print(f"Price range: ${min(prices):.2f} - ${max(prices):.2f}")
        print(f"Average: ${sum(prices) / len(prices):.2f}")
        print(f"Median: ${sorted(prices)[len(prices)//2]:.2f}")
    if ratings:
        print(f"Average rating: {sum(ratings) / len(ratings):.2f}/5")
    print()

def main():
    parser = argparse.ArgumentParser(description='Walmart product search')
    subparsers = parser.add_subparsers(dest='cmd', help='Command')
    
    # Search
    search_parser = subparsers.add_parser('search')
    search_parser.add_argument('query')
    search_parser.add_argument('max_price', type=float)
    search_parser.add_argument('--limit', type=int, default=20)
    search_parser.add_argument('--sort', choices=['relevance', 'price', 'rating', 'best_seller', 'new'], default='relevance')
    
    # Cheapest
    cheap_parser = subparsers.add_parser('cheapest')
    cheap_parser.add_argument('query')
    cheap_parser.add_argument('max_price', type=float)
    
    # Stats
    stats_parser = subparsers.add_parser('stats')
    stats_parser.add_argument('query')
    stats_parser.add_argument('max_price', type=float, nargs='?', default=None)
    
    args = parser.parse_args()
    
    if args.cmd == 'search':
        cmd_search(args.query, args.max_price, limit=args.limit, sort=args.sort)
    elif args.cmd == 'cheapest':
        cmd_cheapest(args.query, args.max_price)
    elif args.cmd == 'stats':
        cmd_stats(args.query, max_price=args.max_price)
    else:
        print(__doc__)

if __name__ == '__main__':
    main()
