#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Microcenter background scraper worker.
Runs continuously, scraping slowly throughout the hour.
Stores results in cache for hourly processing.

Usage:
  ./microcenter_scraper_worker.py --interval 10 --queries "RTX 6000" "A100"
"""
import sys
import json
import time
import os
from pathlib import Path
from datetime import datetime
from urllib.parse import quote
import argparse

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Error: requests or BeautifulSoup4 not installed", file=sys.stderr)
    sys.exit(1)

WORKSPACE = Path.home() / '.openclaw' / 'workspace'
CACHE_DIR = WORKSPACE / 'microcenter_scrape_cache'
CACHE_DIR.mkdir(exist_ok=True)

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

def fetch_page(url, timeout=10):
    """Fetch page with retry."""
    try:
        headers = {'User-Agent': UA}
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Fetch failed for {url}: {e}", file=sys.stderr)
        return None

def scrape_query(query, max_price=None):
    """Scrape Microcenter search for one query."""
    # Microcenter search URL format
    search_url = f"https://www.microcenter.com/search/search_results.aspx?N=&NR=&Ntt={quote(query)}&bcp=c.20000058"
    
    print(f"[{datetime.now().isoformat()}] Scraping Microcenter: {query}", file=sys.stderr)
    
    html = fetch_page(search_url)
    if not html:
        return []
    
    try:
        soup = BeautifulSoup(html, 'html.parser')
        
        # Microcenter uses product grid items
        products = soup.find_all('div', class_='product')
        if not products:
            # Alternative selector
            products = soup.find_all('div', class_='productListItem')
        
        results = []
        for product in products[:20]:  # Limit per query
            try:
                # Title
                title_elem = product.find('a', class_='productTitle')
                if not title_elem:
                    title_elem = product.find('h2', class_='')
                if not title_elem:
                    continue
                title = title_elem.get_text(strip=True)
                
                # Link
                link_elem = product.find('a', class_='productTitle')
                if not link_elem:
                    link_elem = product.find('a', href=True)
                if not link_elem:
                    continue
                href = link_elem.get('href', '')
                link = 'https://www.microcenter.com' + href if not href.startswith('http') else href
                
                # SKU/ID
                sku_elem = product.find('div', class_='productSku')
                sku = sku_elem.get_text(strip=True) if sku_elem else 'N/A'
                
                # Price
                price_elem = product.find('div', class_='productPrice')
                if not price_elem:
                    price_elem = product.find('span', class_='price')
                price_text = price_elem.get_text(strip=True) if price_elem else '$0'
                
                import re
                price_match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
                price = float(price_match.group(1).replace(',', '')) if price_match else 0
                
                # Filter by max price
                if max_price and price > max_price:
                    continue
                if price == 0:
                    continue
                
                # Availability
                avail_elem = product.find('span', class_='availability')
                if not avail_elem:
                    avail_elem = product.find('div', class_='status')
                availability = avail_elem.get_text(strip=True) if avail_elem else 'Unknown'
                
                # Rating (if available)
                rating_elem = product.find('span', class_='rating')
                rating_text = rating_elem.get_text(strip=True) if rating_elem else '0'
                rating_match = re.search(r'([\d.]+)', rating_text)
                rating = float(rating_match.group(1)) if rating_match else 0
                
                results.append({
                    'sku': sku,
                    'title': title,
                    'price': price,
                    'rating': rating,
                    'availability': availability,
                    'link': link,
                    'query': query,
                    'scraped_at': datetime.now().isoformat()
                })
            except Exception as e:
                continue
        
        print(f"[{datetime.now().isoformat()}] Found {len(results)} products for '{query}'", file=sys.stderr)
        return results
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Parse error for {query}: {e}", file=sys.stderr)
        return []

def append_cache(query, products):
    """Append products to hourly cache file."""
    cache_file = CACHE_DIR / f"{datetime.now().strftime('%Y-%m-%d_%H')}.json"
    
    data = []
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text())
        except:
            data = []
    
    # Add new products (dedup by SKU)
    existing_skus = {p['sku'] for p in data}
    for p in products:
        if p['sku'] not in existing_skus:
            data.append(p)
            existing_skus.add(p['sku'])
    
    cache_file.write_text(json.dumps(data, indent=2))

def main():
    parser = argparse.ArgumentParser(description='Microcenter background scraper')
    parser.add_argument('--interval', type=int, default=10, help='Seconds between scrapes')
    parser.add_argument('--queries', nargs='+', required=True, help='Queries to scrape')
    parser.add_argument('--max-price', type=float, help='Max price filter')
    parser.add_argument('--duration', type=int, default=3600, help='Run for this many seconds (default: 1 hour)')
    
    args = parser.parse_args()
    
    print(f"[{datetime.now().isoformat()}] Starting Microcenter scraper worker", file=sys.stderr)
    print(f"  Queries: {args.queries}", file=sys.stderr)
    print(f"  Interval: {args.interval}s", file=sys.stderr)
    print(f"  Duration: {args.duration}s ({args.duration/3600:.1f}h)", file=sys.stderr)
    
    start_time = time.time()
    query_idx = 0
    
    while time.time() - start_time < args.duration:
        # Rotate through queries
        query = args.queries[query_idx % len(args.queries)]
        query_idx += 1
        
        products = scrape_query(query, args.max_price)
        if products:
            append_cache(query, products)
        
        # Wait before next scrape
        remaining = args.duration - (time.time() - start_time)
        if remaining > 0:
            sleep_time = min(args.interval, remaining)
            time.sleep(sleep_time)
    
    print(f"[{datetime.now().isoformat()}] Worker complete", file=sys.stderr)

if __name__ == '__main__':
    main()
