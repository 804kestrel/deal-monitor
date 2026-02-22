# Deal Monitor v2 — Optimized Schedule & Token Reduction

**Goal:** Twice-daily comprehensive reports + hourly eBay alerts, with zero token waste.

## Architecture

```
deal-monitor/
  .env                          # API keys (git-ignored)
  .env.example                  # Template
  
  # Query tools (real-time, fresh API calls)
  ebay_query.py                 # eBay OAuth API
  bestbuy_query.py              # Best Buy official API
  walmart_query.py              # Walmart product API
  amazon_query.py               # Amazon targeted scraper
  
  # Background workers (gentle, hourly cache)
  amazon_scraper_worker.py      # Scrapes 7am-8am (cache: 55min)
  microcenter_scraper_worker.py # Scrapes 7am-8am (cache: 55min)
  
  # Orchestration
  combined_deal_monitor.py      # Main aggregator (2 modes: scheduled/hourly)
  monitor_scheduled.sh          # Wrapper for 8am/8pm
  ebay_monitor_hourly.sh        # Wrapper for hourly eBay alerts
  
  # Data optimization
  deal_cleaner.py               # Token reduction: strip boilerplate, compress
  
  # Logs
  /tmp/ebay_hourly_monitor.log
  /tmp/deal_monitor_scheduled.log
  /tmp/amazon_worker.log (background scraper)
```

## Schedule

### Background Scrapers (Amazon, Microcenter)
- **7:05 AM ET:** Start scraping (55-min gentle run)
  - Amazon: 15s intervals between queries
  - Microcenter: same pattern
  - Results → hourly cache files (`amazon_scrape_cache/2026-02-21_07.json`, etc.)
  
### Scheduled Reports (8am & 8pm ET)
- **Always send** (even if no deals)
- Includes all platforms: eBay (fresh) + Amazon (cache) + Best Buy (fresh) + Walmart (fresh) + Microcenter (cache)
- Summary format: deal counts per platform, top 2 per platform

### Hourly eBay Monitor (9am–11pm ET)
- **Hourly at :00 (every hour)**
- eBay-only, fresh API calls
- **Only sends Telegram if deals found** (zero noise)
- Logs to `/tmp/ebay_hourly_monitor.log`

---

## Token Optimization: Data Cleaning

**The Problem:** Raw scrape data is huge—HTML artifacts, whitespace, boilerplate text that LLMs skip anyway.

**The Solution:** `deal_cleaner.py` pre-processes all data:

1. **Title compression** — Remove boilerplate suffixes
   - `"NVIDIA RTX 6000 Ada GPU Card 48GB GDDR6 Memory Professional"` → `"RTX 6000 Ada 48GB"`
   
2. **Field stripping** — Keep only useful data
   - Remove: `reviews_count`, `availability_text`, `html_snippets`
   - Keep: `sku`, `title`, `price`, `rating`, `condition`, `url`
   
3. **Compact JSON** — No whitespace, no indent
   - Before: `json.dumps(data, indent=2)` → ~50KB per cache
   - After: `json.dumps(data, separators=(',', ':'))` → ~15KB per cache
   
4. **Applied at every layer:**
   - Scrapers clean before caching
   - Combined monitor cleans on read
   - Telegram alert includes only relevant fields

**Token Savings:** ~60–70% reduction in data size passed to LLMs, without losing deal accuracy.

---

## Cron Configuration

```bash
# Background scrapers (Amazon, Microcenter)
# Run daily 7am-8am (55-min window)
5 7 * * * /home/daniel/Kestrel/projects/deal-monitor/amazon_scraper_worker.py \
  --queries "RTX 6000" "A100" --interval 15 --duration 3300 \
  >> /tmp/amazon_worker.log 2>&1

5 7 * * * /home/daniel/Kestrel/projects/deal-monitor/microcenter_scraper_worker.py \
  --queries "RTX 6000" "A100" --interval 15 --duration 3300 \
  >> /tmp/microcenter_worker.log 2>&1

# Scheduled reports (8am & 8pm ET) — ALWAYS SEND
0 8 * * * /home/daniel/Kestrel/projects/deal-monitor/monitor_scheduled.sh \
  >> /tmp/deal_monitor_scheduled.log 2>&1

0 20 * * * /home/daniel/Kestrel/projects/deal-monitor/monitor_scheduled.sh \
  >> /tmp/deal_monitor_scheduled.log 2>&1

# Hourly eBay alerts (9am-11pm ET) — DEALS ONLY
0 9-23 * * * /home/daniel/Kestrel/projects/deal-monitor/ebay_monitor_hourly.sh \
  >> /tmp/ebay_hourly_monitor.log 2>&1
```

### Install Cron

```bash
# Save to temp file
cat > /tmp/deal_monitor_cron.txt << 'EOF'
5 7 * * * /home/daniel/Kestrel/projects/deal-monitor/amazon_scraper_worker.py --queries "RTX 6000" "A100" --interval 15 --duration 3300 >> /tmp/amazon_worker.log 2>&1
5 7 * * * /home/daniel/Kestrel/projects/deal-monitor/microcenter_scraper_worker.py --queries "RTX 6000" "A100" --interval 15 --duration 3300 >> /tmp/microcenter_worker.log 2>&1
0 8 * * * /home/daniel/Kestrel/projects/deal-monitor/monitor_scheduled.sh >> /tmp/deal_monitor_scheduled.log 2>&1
0 20 * * * /home/daniel/Kestrel/projects/deal-monitor/monitor_scheduled.sh >> /tmp/deal_monitor_scheduled.log 2>&1
0 9-23 * * * /home/daniel/Kestrel/projects/deal-monitor/ebay_monitor_hourly.sh >> /tmp/ebay_hourly_monitor.log 2>&1
EOF

# Install
crontab /tmp/deal_monitor_cron.txt

# Verify
crontab -l
```

---

## Manual Testing

### Test scheduled report (8am/8pm mode)
```bash
./monitor_scheduled.sh
```
**Expected:** Always sends Telegram with summary (even if no deals)

### Test hourly eBay alert (deals-only mode)
```bash
./ebay_monitor_hourly.sh
```
**Expected:** Only sends Telegram if eBay found deals

### Test individual tools
```bash
# eBay
./ebay_query.py cheapest "RTX 6000 Blackwell" 7500

# Best Buy
./bestbuy_query.py cheapest "RTX 6000" 8000

# Walmart
./walmart_query.py cheapest "RTX 6000" 10000

# Amazon (no background scraper — real-time search)
./amazon_query.py cheapest "RTX 6000" 10000
```

---

## Log Files

- **`/tmp/ebay_hourly_monitor.log`** — Hourly eBay alerts (deals-only)
- **`/tmp/deal_monitor_scheduled.log`** — 8am/8pm scheduled reports
- **`/tmp/amazon_worker.log`** — Background scraper output
- **`/tmp/microcenter_worker.log`** — Background scraper output

**Tail all logs:**
```bash
tail -f /tmp/*monitor*.log /tmp/*worker*.log
```

---

## Configuration (`.env` Template)

See `.env.example` — includes:
- `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET`, `EBAY_REFRESH_TOKEN`
- `BESTBUY_API_KEY`
- `WALMART_API_KEY` (when obtained)
- `MONITOR_QUERIES` (comma-separated search terms)
- `MONITOR_MAX_PRICES` (comma-separated prices)

---

## Next Steps

1. ✅ Scheduled 8am/8pm reports (complete)
2. ✅ Hourly eBay deals-only alerts (complete)
3. ✅ Token optimization via data cleaning (complete)
4. [ ] Install cron jobs
5. [ ] Monitor logs for 24h stability
6. [ ] Add Newegg integration (future)

---

## API Rate Limits

- **eBay:** 10,000 req/day (plenty)
- **Best Buy:** 3 req/sec (plenty)
- **Walmart:** 1,000 req/hour (plenty)
- **Amazon:** Custom scraper, gentle 15s intervals (safe)
- **Microcenter:** Custom scraper, gentle intervals (safe)

No risk of rate-limiting with current schedule.
