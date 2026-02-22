# Deal Monitor Setup

Centralized deal hunting across multiple retailers.

## Structure

```
deal-monitor/
  .env                          # Your API keys (never commit)
  .env.example                  # Template
  ebay_query.py                 # eBay search tool
  amazon_query.py               # Amazon search tool
  bestbuy_query.py              # Best Buy search tool (soon)
  amazon_scraper_worker.py      # Background Amazon scraper
  combined_deal_monitor.py      # Hourly report + monitor
  docs/
    SETUP.md
    USAGE.md
    API_KEYS.md
    ARCHITECTURE.md
```

## Quick Start

### 1. Copy config template
```bash
cp .env.example .env
```

### 2. Add API keys to `.env`
```bash
# Edit .env and add:
EBAY_CLIENT_ID=your_id
EBAY_CLIENT_SECRET=your_secret
EBAY_REFRESH_TOKEN=your_token
BESTBUY_API_KEY=your_key
```

### 3. Test eBay search
```bash
./ebay_query.py cheapest "RTX 6000 Blackwell" 7500
```

### 4. Test Amazon search
```bash
./amazon_query.py cheapest "RTX 6000" 10000
```

### 5. Set up cron (when ready)
```bash
# See cron examples below
```

## API Keys

### eBay
1. Go to https://developer.ebay.com
2. Create an app (RESTful, Production)
3. Copy Client ID + Secret
4. Authorize to get Refresh Token (user consent flow)
5. Paste all three into `.env`

### Best Buy
1. Go to https://developer.bestbuy.com
2. Sign up (free, instant)
3. Copy API Key
4. Paste into `.env` as `BESTBUY_API_KEY`

### Walmart (Future)
- API key added to `.env` when ready

## Cron Setup

### Option 1: Hourly Reports Only (No Scraping)
```bash
# Run monitor at top of hour
0 8-23 * * * cd /home/daniel/Kestrel/projects/deal-monitor && \
  ./combined_deal_monitor.py --ebay-query "RTX 6000 Blackwell" --ebay-price 7500
```

### Option 2: With Amazon Scraping (Recommended)
```bash
# Start scraper at :05 (runs 55 min)
5 7-23 * * * cd /home/daniel/Kestrel/projects/deal-monitor && \
  ./amazon_scraper_worker.py --queries "RTX 6000" "A100" --max-price 10000 >> /tmp/amazon_worker.log 2>&1 &

# Monitor at :00 (8am first, then hourly)
0 8-23 * * * cd /home/daniel/Kestrel/projects/deal-monitor && \
  ./combined_deal_monitor.py --ebay-query "RTX 6000 Blackwell" --ebay-price 7500 --amazon-price 10000
```

## Tools

### eBay Query Tool
```bash
./ebay_query.py cheapest "RTX 6000 Blackwell" 7500
./ebay_query.py best "RTX 6000 Blackwell" 7500 --min-feedback 500
./ebay_query.py list "RTX 6000 Blackwell" 7500 --limit 10
./ebay_query.py stats "RTX 6000 Blackwell"
```

### Amazon Query Tool
```bash
./amazon_query.py cheapest "RTX 6000" 10000
./amazon_query.py search "RTX 6000" 10000 --limit 20 --sort price
./amazon_query.py stats "RTX 6000"
```

### Best Buy Query Tool (Coming)
```bash
./bestbuy_query.py cheapest "RTX 6000" 7500
./bestbuy_query.py search "RTX 6000" 7500 --limit 20
./bestbuy_query.py stats "RTX 6000"
```

## Logs

- `/tmp/amazon_worker.log` — scraper activity
- `/tmp/combined_monitor.log` — monitor + Telegram
- `amazon_scrape_cache/` — hourly JSON caches

## Environment Variables

Load from `.env`:
```bash
export $(cat .env | grep -v '^#' | xargs)
./ebay_query.py cheapest "RTX 6000" 7500
```

Or inline:
```bash
BESTBUY_API_KEY=your_key ./bestbuy_query.py cheapest "RTX 6000" 7500
```

## Architecture

- **eBay:** Official API (OAuth, real-time)
- **Amazon:** Web scraping (gentle, ~15s intervals)
- **Best Buy:** Official API (instant key, no approval)
- **Walmart:** Official API (pending)
- **Microcenter:** Web scraping (pending)

## Next Steps

1. ✅ eBay integration complete
2. ✅ Amazon scraper complete
3. ⏳ Best Buy API tool
4. ⏳ Walmart API tool
5. ⏳ Unified scanner (all retailers)
