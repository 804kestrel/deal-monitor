#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Amazon background scraper worker.
Runs continuously, scraping slowly throughout the hour.
Stores results in cache for hourly processing.

Usage:
  ./amazon_scraper_worker.py --interval 10 --queries "RTX 6000" "A100"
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

try:
    from deal_cleaner import clean_product, compress_json_cache
except ImportError:
    def clean_product(p, platform='amazon'):
        return p
    def compress_json_cache(data):
        return json.dumps(data, separators=(',', ':'))

WORKSPACE = Path.home() / '.openclaw' / 'workspace'
CACHE_DIR = WORKSPACE / 'amazon_scrape_cache'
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
    """Scrape Amazon search for one query."""
    search_url = f"https://www.amazon.com/s?k={quote(query)}"
    
    print(f"[{datetime.now().isoformat()}] Scraping: {query}", file=sys.stderr)
    
    html = fetch_page(search_url)
    if not html:
        return []
    
    try:
        soup = BeautifulSoup(html, 'html.parser')
        products = soup.find_all('div', {'data-component-type': 's-search-result'})
        
        results = []
        for product in products[:20]:  # Limit per query
            try:
                # Title
                title_elem = product.find('h2', class_='s-size-mini')
                if not title_elem:
                    continue
                title = title_elem.get_text(strip=True)
                
                # Link
                link_elem = product.find('a', class_='s-underline-text')
                if not link_elem:
                    continue
                link = 'https://www.amazon.com' + link_elem.get('href', '')
                
                # ASIN
                import re
                asin = re.search(r'/dp/([A-Z0-9]+)', link)
                asin = asin.group(1) if asin else 'N/A'
                
                # Price
                price_elem = product.find('span', class_='a-price-whole')
                price_text = price_elem.get_text(strip=True) if price_elem else '$0'
                price = float(price_text.replace('$', '').replace(',', '') or 0)
                
                # Filter by max price
                if max_price and price > max_price:
                    continue
                
                if price == 0:
                    continue
                
                # Rating
                rating_elem = product.find('span', class_='a-icon-star-small')
                rating_text = rating_elem.get_text(strip=True) if rating_elem else '0'
                import re
                rating_match = re.search(r'([\d.]+)', rating_text)
                rating = float(rating_match.group(1)) if rating_match else 0
                
                results.append({
                    'asin': asin,
                    'title': title,
                    'price': price,
                    'rating': rating,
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
    """Append products to hourly cache file (cleaned, compact format)."""
    cache_file = CACHE_DIR / f"{datetime.now().strftime('%Y-%m-%d_%H')}.json"
    
    data = []
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text())
        except:
            data = []
    
    # Add new products (dedup by ASIN), cleaned
    existing_asins = {p.get('asin', p.get('sku', '')) for p in data}
    for p in products:
        asin = p.get('asin', '')
        if asin not in existing_asins:
            # Clean product before cache
            cleaned = clean_product(p, 'amazon')
            data.append(cleaned)
            existing_asins.add(asin)
    
    # Write compact JSON (no whitespace, reduces token usage)
    cache_file.write_text(compress_json_cache(data))
    print(f"[{datetime.now().isoformat()}] Cached {len(data)} products to {cache_file.name}", file=sys.stderr)

def main():
    parser = argparse.ArgumentParser(description='Amazon background scraper')
    parser.add_argument('--interval', type=int, default=10, help='Seconds between scrapes')
    parser.add_argument('--queries', nargs='+', required=True, help='Queries to scrape')
    parser.add_argument('--max-price', type=float, help='Max price filter')
    parser.add_argument('--duration', type=int, default=3600, help='Run for this many seconds (default: 1 hour)')
    
    args = parser.parse_args()
    
    print(f"[{datetime.now().isoformat()}] Starting Amazon scraper worker", file=sys.stderr)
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
