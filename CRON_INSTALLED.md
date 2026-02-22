# Cron Installation Complete ✅

**Installed:** 2026-02-21 23:22 EST  
**Status:** Live and active

## Schedule Overview

| Time | Task | Platform | Mode | Log |
|---|---|---|---|---|
| **7:05 AM** | Amazon scraper | Amazon | Background (55 min) | `/tmp/amazon_worker.log` |
| **7:05 AM** | Microcenter scraper | Microcenter | Background (55 min) | `/tmp/microcenter_worker.log` |
| **8:00 AM** | Comprehensive report | All 5 platforms | Always send | `/tmp/deal_monitor_scheduled.log` |
| **9am–11pm** | eBay hourly alerts | eBay only | Deals-only | `/tmp/ebay_hourly_monitor.log` |
| **8:00 PM** | Comprehensive report | All 5 platforms | Always send | `/tmp/deal_monitor_scheduled.log` |

## Crontab Entries

```bash
# Background scrapers (7:05am ET, 55-min run)
5 7 * * * /home/daniel/Kestrel/projects/deal-monitor/amazon_scraper_worker.py --queries "RTX 6000" "A100" --interval 15 --duration 3300 >> /tmp/amazon_worker.log 2>&1
5 7 * * * /home/daniel/Kestrel/projects/deal-monitor/microcenter_scraper_worker.py --queries "RTX 6000" "A100" --interval 15 --duration 3300 >> /tmp/microcenter_worker.log 2>&1

# Scheduled reports (8am & 8pm ET, always send)
0 8 * * * /home/daniel/Kestrel/projects/deal-monitor/monitor_scheduled.sh >> /tmp/deal_monitor_scheduled.log 2>&1
0 20 * * * /home/daniel/Kestrel/projects/deal-monitor/monitor_scheduled.sh >> /tmp/deal_monitor_scheduled.log 2>&1

# Hourly eBay alerts (9am–11pm ET, deals-only)
0 9-23 * * * /home/daniel/Kestrel/projects/deal-monitor/ebay_monitor_hourly.sh >> /tmp/ebay_hourly_monitor.log 2>&1
```

## First Report

**Tomorrow (2026-02-22) at 8:00 AM EST:** First comprehensive report (all platforms).

Expected output:
- eBay: Fresh API call → newest listings filtered by price
- Amazon: Cached results from 7am scraper (cleaned, compressed)
- Best Buy: Fresh API call
- Walmart: Fresh API call
- Microcenter: Cached results from 7am scraper

**Single Telegram message** with deal counts per platform + top 2 deals per platform.

## Monitoring Logs

**Real-time tail all logs:**
```bash
tail -f /tmp/amazon_worker.log /tmp/microcenter_worker.log /tmp/deal_monitor_scheduled.log /tmp/ebay_hourly_monitor.log
```

**Specific log:**
```bash
tail -f /tmp/deal_monitor_scheduled.log  # Next reports at 8am & 8pm
tail -f /tmp/ebay_hourly_monitor.log     # Hourly eBay updates (if deals found)
tail -f /tmp/amazon_worker.log           # Background scraper (7am start)
```

## Verification

Crontab verified:
```bash
$ crontab -l
# (shows all 5 entries above)
```

All scripts executable:
```bash
-rwxrwxr-x combined_deal_monitor.py
-rwxrwxr-x monitor_scheduled.sh
-rwxrwxr-x ebay_monitor_hourly.sh
-rwxrwxr-x amazon_scraper_worker.py
-rwxrwxr-x microcenter_scraper_worker.py
```

## Configuration

All settings in `/home/daniel/Kestrel/projects/deal-monitor/.env`:
- eBay OAuth: `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET`, `EBAY_REFRESH_TOKEN`
- Best Buy: `BESTBUY_API_KEY`
- Walmart: `WALMART_API_KEY`
- Monitor queries: `EBAY_QUERY`, `AMAZON_QUERY`, `BESTBUY_QUERY`, etc.
- Monitor max prices: `EBAY_MAX_PRICE`, `AMAZON_MAX_PRICE`, `BESTBUY_MAX_PRICE`, etc.

## Next Steps

1. Monitor 8am report tomorrow (check Telegram + `/tmp/deal_monitor_scheduled.log`)
2. Verify hourly eBay alerts (should only appear if deals found)
3. Check background scraper logs at 7am (should finish by 7:55am)
4. Adjust queries/prices in `.env` as needed

---

**System Ready.** 🎯
