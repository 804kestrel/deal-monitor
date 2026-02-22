#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
CDW background scraper — twice daily mode.
"""
import sys, json, time, os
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
CACHE_DIR = WORKSPACE / 'cdw_scrape_cache'
CACHE_DIR.mkdir(exist_ok=True)

UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

def fetch_page(url, timeout=10):
    try:
        resp = requests.get(url, headers={'User-Agent': UA}, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except Exception as e:
        print(f"[{datetime.now().isoformat()}] Fetch failed: {e}", file=sys.stderr)
        return None

def scrape_query(query, max_price=None):
    search_url = f"https://www.cdw.com/search?key={quote(query)}"
    
    print(f"[{datetime.now().isoformat()}] Scraping CDW: {query}", file=sys.stderr)
    
    html = fetch_page(search_url)
    if not html:
        return []
    
    try:
        soup = BeautifulSoup(html, 'html.parser')
        results = []
        
        items = soup.find_all('div', class_='product-card')
        if not items:
            items = soup.find_all('div', {'data-itemid': True})
        
        for item in items[:15]:
            try:
                title_elem = item.find('a', class_='product-name')
                if not title_elem:
                    title_elem = item.find('h2')
                if not title_elem:
                    continue
                title = title_elem.get_text(strip=True)
                
                link = title_elem.get('href', '') if title_elem.name == 'a' else ''
                if not link.startswith('http'):
                    link = 'https://www.cdw.com' + link if link else ''
                
                price_elem = item.find('span', class_='product-price')
                if not price_elem:
                    price_elem = item.find('div', class_='price')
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
                availability = avail_elem.get_text(strip=True) if avail_elem else 'Available'
                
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
    cache_file = CACHE_DIR / f"{datetime.now().strftime('%Y-%m-%d')}_cdw.json"
    
    data = []
    if cache_file.exists():
        try:
            data = json.loads(cache_file.read_text())
        except:
            data = []
    
    existing = {p['title'] for p in data}
    for p in products:
        if p['title'] not in existing:
            data.append(p)
            existing.add(p['title'])
    
    cache_file.write_text(json.dumps(data, indent=2))

def main():
    parser = argparse.ArgumentParser(description='CDW scraper (twice daily)')
    parser.add_argument('--interval', type=int, default=15)
    parser.add_argument('--queries', nargs='+', required=True)
    parser.add_argument('--max-price', type=float)
    parser.add_argument('--duration', type=int, default=3300)
    
    args = parser.parse_args()
    
    print(f"[{datetime.now().isoformat()}] CDW scraper starting", file=sys.stderr)
    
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
    
    print(f"[{datetime.now().isoformat()}] CDW scraper complete", file=sys.stderr)

if __name__ == '__main__':
    main()
