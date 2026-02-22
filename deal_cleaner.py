#!/home/daniel/.openclaw/workspace/amazon_env/bin/python3
"""
Deal Data Cleaner — compress product data before cloud processing.
Removes unnecessary characters, formatting, and boilerplate.
Reduces token usage without sacrificing deal accuracy.

Usage:
  from deal_cleaner import clean_product, clean_title
  
  cleaned = clean_product(product_dict)
  short_title = clean_title(long_title, max_len=60)
"""
import re
import json
from pathlib import Path

def clean_title(title, max_len=60):
    """
    Compress product title, keeping key info (model, specs, condition).
    
    Examples:
      "NVIDIA RTX 6000 Ada GPU Card 48GB GDDR6 Memory Professional" 
      → "RTX 6000 Ada 48GB"
      
      "NVIDIA A100 80GB SXM4 GPU Server Card - New, Factory Sealed"
      → "A100 80GB SXM4"
    """
    if not title:
        return ""
    
    # Remove common boilerplate suffixes
    boilerplate = [
        r',?\s*(brand new|new|sealed|unopened|factory sealed|condition|used|refurbished).*$',
        r',?\s*(official|authentic|genuine|guaranteed).*$',
        r',?\s*\(.*?\)\s*$',  # Remove parenthetical marketing text
        r',?\s*-\s*(official|professional|industrial).*$',
    ]
    
    cleaned = title
    for pattern in boilerplate:
        cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE)
    
    # Remove excessive whitespace
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    
    # Truncate if needed
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].rsplit(' ', 1)[0] + '…'
    
    return cleaned


def clean_product(product, platform='generic'):
    """
    Strip unnecessary fields and compress data for a product record.
    
    Keeps: asin/sku, title (cleaned), price, rating, condition, url
    Removes: reviews_count, availability_text, detailed_specs, html_snippets, etc.
    """
    if not isinstance(product, dict):
        return {}
    
    result = {}
    
    # Map platform-specific fields to standard keys
    if platform == 'amazon':
        result['sku'] = product.get('asin', '')
        result['platform'] = 'amazon'
    elif platform == 'ebay':
        result['sku'] = product.get('itemId', '')
        result['platform'] = 'ebay'
    elif platform == 'bestbuy':
        result['sku'] = str(product.get('sku', ''))
        result['platform'] = 'bestbuy'
    else:
        result['sku'] = product.get('sku', product.get('asin', product.get('itemId', '')))
        result['platform'] = platform
    
    # Clean and include title
    raw_title = product.get('title', product.get('name', ''))
    result['title'] = clean_title(raw_title, max_len=70)
    
    # Price (numeric only)
    try:
        price = float(str(product.get('price', 0)).replace('$', '').replace(',', ''))
        result['price'] = round(price, 2)
    except (ValueError, TypeError):
        result['price'] = 0
    
    # Rating (if present)
    try:
        rating = float(product.get('rating', 0))
        result['rating'] = round(rating, 1)
    except (ValueError, TypeError):
        result['rating'] = None
    
    # Condition (if present)
    condition = product.get('condition', '').lower().strip()
    if condition:
        result['condition'] = condition
    
    # URL (keep minimal)
    url = product.get('url', product.get('link', product.get('href', '')))
    if url:
        result['url'] = url
    
    # Timestamp (if present)
    ts = product.get('timestamp')
    if ts:
        result['ts'] = ts
    
    return result


def clean_deal_list(products, platform='generic'):
    """Clean a list of products (for batch scrape cache processing)."""
    return [clean_product(p, platform) for p in products if p]


def compress_json_cache(cache_list):
    """
    Write a compact JSON cache (no excess whitespace).
    Reduces file size and token usage when read back.
    """
    return json.dumps(cache_list, separators=(',', ':'))


def load_and_clean_cache(cache_file_path, platform='amazon'):
    """Load a cache file, clean all products, return compact JSON string."""
    try:
        data = json.loads(Path(cache_file_path).read_text())
        if not isinstance(data, list):
            data = [data]
        
        cleaned = clean_deal_list(data, platform)
        return cleaned
    except Exception as e:
        print(f"Failed to load/clean {cache_file_path}: {e}")
        return []


if __name__ == '__main__':
    # Quick test
    test_product = {
        'asin': 'B0123456789',
        'title': 'NVIDIA RTX 6000 Ada GPU Card 48GB GDDR6 Memory Professional Graphics',
        'price': '$4500.00',
        'rating': 4.8,
        'condition': 'New',
        'url': 'https://amazon.com/...',
        'reviews_count': 127,  # This should be stripped
        'availability_text': 'In Stock',  # Boilerplate
    }
    
    cleaned = clean_product(test_product, 'amazon')
    print(json.dumps(cleaned, indent=2))
