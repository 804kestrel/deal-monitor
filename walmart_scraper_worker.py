#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Walmart background scraper worker — twice daily mode.
Scrapes gently throughout a 55-minute window.

Usage:
  ./walmart_scraper_worker.py --interval 15 --queries "RTX 6000" "A100"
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
CACHE_DIR = WORKSPACE / 'walmart_scrape_cache'
CACHE_DIR.mkdir(exist_ok=True)

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

def fetch_page(url, timeout=10):
    """Fetch page with user-agent."""
    try:
        headers = {'User-Agent': UA}
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Fetch failed: {e}", file=sys.stderr)
        return None

def scrape_query(query, max_price=None):
    """Scrape Walmart search results."""
    search_url = f"https://www.walmart.com/search?q={quote(query)}"
    
    print(f"[{datetime.now().isoformat()}] Scraping Walmart: {query}", file=sys.stderr)
    
    html = fetch_page(search_url)
    if not html:
        return []
    
    try:
        soup = BeautifulSoup(html, 'html.parser')
        results = []
        
        # Walmart product items
        items = soup.find_all('div', class_='search-result')
        if not items:
            items = soup.find_all('div', {'data-testid': 'ProductTile'})
        
        for item in items[:15]:
            try:
                # Title
                title_elem = item.find('a', class_='productTitle')
                if not title_elem:
                    title_elem = item.find('span', class_='product-title')
                if not title_elem:
                    continue
                title = title_elem.get_text(strip=True)
                
                # Link
                link_elem = item.find('a', href=True)
                if not link_elem:
                    continue
                href = link_elem.get('href', '')
                link = 'https://www.walmart.com' + href if not href.startswith('http') else href
                
                # Price
                price_elem = item.find('span', class_='lob-price')
                if not price_elem:
                    price_elem = item.find('div', class_='productPrice')
                price_text = price_elem.get_text(strip=True) if price_elem else '$0'
                
                import re
                price_match = re.search(r'\$?([\d,]+\.?\d*)', price_text)
                price = float(price_match.group(1).replace(',', '')) if price_match else 0
                
                if max_price and price > max_price:
                    continue
                if price == 0:
                    continue
                
                # Availability
                avail_elem = item.find('span', class_='availability')
                availability = avail_elem.get_text(strip=True) if avail_elem else 'In Stock'
                
                results.append({
                    'title': title,
                    'price': price,
                    'availability': availability,
                    'link': link,
                    'query': query,
                    'scraped_at': datetime.now().isoformat()
                })
            except Exception:
                continue
        
        print(f"[{datetime.now().isoformat()}] Found {len(results)} products", file=sys.stderr)
        return results
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Parse error: {e}", file=sys.stderr)
        return []

def append_cache(products):
    """Append to today's cache."""
    cache_file = CACHE_DIR / f"{datetime.now().strftime('%Y-%m-%d')}_walmart.json"
    
    data = []
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text())
        except:
            data = []
    
    # Dedup by title
    existing_titles = {p['title'] for p in data}
    for p in products:
        if p['title'] not in existing_titles:
            data.append(p)
            existing_titles.add(p['title'])
    
    cache_file.write_text(json.dumps(data, indent=2))

def main():
    parser = argparse.ArgumentParser(description='Walmart background scraper (twice daily)')
    parser.add_argument('--interval', type=int, default=15, help='Seconds between scrapes')
    parser.add_argument('--queries', nargs='+', required=True, help='Queries to scrape')
    parser.add_argument('--max-price', type=float, help='Max price filter')
    parser.add_argument('--duration', type=int, default=3300, help='Run duration (default 55 min)')
    
    args = parser.parse_args()
    
    print(f"[{datetime.now().isoformat()}] Walmart scraper starting (twice daily mode)", file=sys.stderr)
    
    start_time = time.time()
    query_idx = 0
    
    while time.time() - start_time < args.duration:
        query = args.queries[query_idx % len(args.queries)]
        query_idx += 1
        
        products = scrape_query(query, args.max_price)
        if products:
            append_cache(products)
        
        remaining = args.duration - (time.time() - start_time)
        if remaining > 0:
            sleep_time = min(args.interval, remaining)
            time.sleep(sleep_time)
    
    print(f"[{datetime.now().isoformat()}] Walmart scraper complete", file=sys.stderr)

if __name__ == '__main__':
    main()
