#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Amazon Query Tool — targeted product search + scraping.
Search for deals by query, ASIN, or browse deals page.

Usage:
  ./amazon_query.py search "RTX 6000" 10000 --limit 20 --sort price
  ./amazon_query.py product B01ABC123XYZ
  ./amazon_query.py deals "Graphics Cards" 10000 --limit 10
  ./amazon_query.py cheapest "RTX 6000" 10000
  ./amazon_query.py stats "RTX 6000"
"""
import subprocess
import json
import sys
import os
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import quote

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: requests or BeautifulSoup4 not installed", file=sys.stderr)
    print("Install: pip install requests beautifulsoup4", file=sys.stderr)
    sys.exit(1)

WORKSPACE = Path.home() / '.openclaw' / 'workspace'
os.chdir(WORKSPACE)

# User-Agent to avoid being blocked
UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

def fetch_page(url, timeout=10):
    """Fetch a page with proper headers."""
    try:
        headers = {'User-Agent': UA}
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except requests.RequestException as e:
        print(f"Failed to fetch {url}: {e}", file=sys.stderr)
        return None

def parse_price(text):
    """Extract price from text."""
    if not text:
        return 0
    # Match $X.XX or X.XX patterns
    match = re.search(r'\$?([\d,]+\.?\d*)', text)
    if match:
        return float(match.group(1).replace(',', ''))
    return 0

def parse_rating(text):
    """Extract rating from text."""
    if not text:
        return 0
    match = re.search(r'([\d.]+)\s*out', text)
    if match:
        return float(match.group(1))
    return 0

def cmd_search(query, max_price, **kwargs):
    """Search Amazon for products."""
    limit = kwargs.get('limit', 20)
    sort = kwargs.get('sort', 'relevance')
    
    # Build search URL
    search_query = quote(query)
    url = f"https://www.amazon.com/s?k={search_query}"
    
    print(f"Searching Amazon for '{query}'...", file=sys.stderr)
    
    html = fetch_page(url)
    if not html:
        return
    
    soup = BeautifulSoup(html, 'html.parser')
    
    # Find product containers
    products = soup.find_all('div', {'data-component-type': 's-search-result'})
    
    if not products:
        print("No products found", file=sys.stderr)
        return
    
    results = []
    for product in products[:limit * 2]:  # Get extra to filter
        try:
            # Title
            title_elem = product.find('h2', class_='s-size-mini')
            if not title_elem:
                continue
            title = title_elem.get_text(strip=True)
            
            # Link / ASIN
            link_elem = product.find('a', class_='s-underline-text')
            if not link_elem:
                continue
            link = 'https://www.amazon.com' + link_elem.get('href', '')
            asin = re.search(r'/dp/([A-Z0-9]+)', link)
            asin = asin.group(1) if asin else 'N/A'
            
            # Price
            price_elem = product.find('span', class_='a-price-whole')
            price = parse_price(price_elem.get_text() if price_elem else '0')
            
            # Rating
            rating_elem = product.find('span', class_='a-icon-star-small')
            rating = parse_rating(rating_elem.get_text() if rating_elem else '0')
            
            # Review count
            reviews_elem = product.find('span', class_='a-size-base')
            reviews = 0
            if reviews_elem and 'K' in reviews_elem.get_text():
                rev_text = reviews_elem.get_text()
                match = re.search(r'([\d.]+)K?', rev_text)
                if match:
                    reviews = int(float(match.group(1)) * (1000 if 'K' in rev_text else 1))
            
            # Filter by price
            if max_price and price > max_price:
                continue
            
            if price == 0:  # Skip if no price found
                continue
            
            results.append({
                'asin': asin,
                'title': title,
                'price': price,
                'rating': rating,
                'reviews': reviews,
                'link': link,
            })
        except Exception as e:
            continue
    
    if not results:
        print("No products match criteria", file=sys.stderr)
        return
    
    # Sort
    if sort == 'price':
        results.sort(key=lambda x: x['price'])
    elif sort == 'rating':
        results.sort(key=lambda x: -x['rating'])
    elif sort == 'reviews':
        results.sort(key=lambda x: -x['reviews'])
    
    results = results[:limit]
    
    print(f"\n📋 Found {len(results)} products:\n")
    for i, p in enumerate(results, 1):
        print(f"{i}. {p['title'][:70]}")
        print(f"   💰 ${p['price']:.2f} | ⭐ {p['rating']}/5 | 📝 {p['reviews']} reviews")
        print(f"   ASIN: {p['asin']}")
        print(f"   🔗 {p['link']}\n")

def cmd_product(asin):
    """Get details for a specific product by ASIN."""
    url = f"https://www.amazon.com/dp/{asin}"
    
    print(f"Fetching product {asin}...", file=sys.stderr)
    
    html = fetch_page(url)
    if not html:
        return
    
    soup = BeautifulSoup(html, 'html.parser')
    
    try:
        # Title
        title_elem = soup.find('h1', class_='a-size-large')
        if not title_elem:
            title_elem = soup.find('span', id='productTitle')
        title = title_elem.get_text(strip=True) if title_elem else 'N/A'
        
        # Price
        price_elem = soup.find('span', class_='a-price-whole')
        if not price_elem:
            price_elem = soup.find('span', class_='a-price')
        price = parse_price(price_elem.get_text() if price_elem else '0')
        
        # Rating
        rating_elem = soup.find('span', class_='a-icon-star')
        rating = parse_rating(rating_elem.get_text() if rating_elem else '0')
        
        # Availability
        avail_elem = soup.find('div', id='availability')
        availability = avail_elem.get_text(strip=True) if avail_elem else 'Unknown'
        
        print(f"\n📦 PRODUCT: {title}")
        print(f"   ASIN: {asin}")
        print(f"   💰 ${price:.2f}")
        print(f"   ⭐ {rating}/5")
        print(f"   📦 {availability}")
        print(f"   🔗 {url}\n")
    except Exception as e:
        print(f"Failed to parse product: {e}", file=sys.stderr)

def cmd_cheapest(query, max_price, **kwargs):
    """Find cheapest matching product."""
    limit = kwargs.get('limit', 100)
    
    search_query = quote(query)
    url = f"https://www.amazon.com/s?k={search_query}"
    
    print(f"Searching for cheapest '{query}' under ${max_price}...", file=sys.stderr)
    
    html = fetch_page(url)
    if not html:
        return
    
    soup = BeautifulSoup(html, 'html.parser')
    products = soup.find_all('div', {'data-component-type': 's-search-result'})
    
    results = []
    for product in products[:limit]:
        try:
            title_elem = product.find('h2', class_='s-size-mini')
            if not title_elem:
                continue
            title = title_elem.get_text(strip=True)
            
            link_elem = product.find('a', class_='s-underline-text')
            if not link_elem:
                continue
            link = 'https://www.amazon.com' + link_elem.get('href', '')
            asin = re.search(r'/dp/([A-Z0-9]+)', link)
            asin = asin.group(1) if asin else 'N/A'
            
            price_elem = product.find('span', class_='a-price-whole')
            price = parse_price(price_elem.get_text() if price_elem else '0')
            
            if 0 < price <= max_price:
                results.append({'asin': asin, 'title': title, 'price': price, 'link': link})
        except:
            continue
    
    if not results:
        print("No products match price criteria", file=sys.stderr)
        return
    
    results.sort(key=lambda x: x['price'])
    cheapest = results[0]
    
    print(f"\n💰 CHEAPEST: {cheapest['title']}")
    print(f"   Price: ${cheapest['price']:.2f}")
    print(f"   ASIN: {cheapest['asin']}")
    print(f"   🔗 {cheapest['link']}\n")

def cmd_stats(query, **kwargs):
    """Get price statistics for a query."""
    search_query = quote(query)
    url = f"https://www.amazon.com/s?k={search_query}"
    
    print(f"Gathering stats for '{query}'...", file=sys.stderr)
    
    html = fetch_page(url)
    if not html:
        return
    
    soup = BeautifulSoup(html, 'html.parser')
    products = soup.find_all('div', {'data-component-type': 's-search-result'})
    
    prices = []
    for product in products[:100]:
        try:
            price_elem = product.find('span', class_='a-price-whole')
            price = parse_price(price_elem.get_text() if price_elem else '0')
            if price > 0:
                prices.append(price)
        except:
            continue
    
    if not prices:
        print("No pricing data found", file=sys.stderr)
        return
    
    print(f"\n📊 STATS FOR '{query}':\n")
    print(f"Total listings with prices: {len(prices)}")
    print(f"Price range: ${min(prices):.2f} - ${max(prices):.2f}")
    print(f"Average: ${sum(prices) / len(prices):.2f}")
    print(f"Median: ${sorted(prices)[len(prices)//2]:.2f}")
    print()

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    
    cmd = sys.argv[1]
    
    if cmd == 'search' and len(sys.argv) >= 4:
        query = sys.argv[2]
        max_price = float(sys.argv[3])
        kwargs = {'sort': 'relevance', 'limit': 20}
        if '--sort' in sys.argv:
            idx = sys.argv.index('--sort')
            kwargs['sort'] = sys.argv[idx + 1]
        if '--limit' in sys.argv:
            idx = sys.argv.index('--limit')
            kwargs['limit'] = int(sys.argv[idx + 1])
        cmd_search(query, max_price, **kwargs)
    
    elif cmd == 'product' and len(sys.argv) >= 3:
        asin = sys.argv[2]
        cmd_product(asin)
    
    elif cmd == 'cheapest' and len(sys.argv) >= 4:
        query = sys.argv[2]
        max_price = float(sys.argv[3])
        cmd_cheapest(query, max_price)
    
    elif cmd == 'stats' and len(sys.argv) >= 3:
        query = sys.argv[2]
        cmd_stats(query)
    
    else:
        print("Unknown command", file=sys.stderr)
        print(__doc__)
        sys.exit(1)

if __name__ == '__main__':
    main()
