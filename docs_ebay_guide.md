# eBay Query Tool — Interactive Search & Analysis

**Live search without caching.** Ask real-time questions about eBay listings.

## Quick Start

### Find the cheapest deal
```bash
./ebay_query.py cheapest "RTX 6000 Blackwell" 7500
```

**Output:**
```
💰 CHEAPEST: [title]
   Price: $X.XX + $Y.YY shipping = $Z.ZZ
   Seller: [name] ([feedback] feedback)
   Condition: [condition]
   Link: [URL]
```

### Find the best value (price + feedback)
```bash
./ebay_query.py best "RTX 6000 Blackwell" 7500 --min-feedback 500
```

### List all deals with filters
```bash
./ebay_query.py list "RTX 6000 Blackwell" 7500 --limit 10 --sort price --min-feedback 500
```

**Sort options:** `price`, `feedback`, `condition`

### Get statistics
```bash
./ebay_query.py stats "RTX 6000 Blackwell"
```

**Shows:**
- Price range, average, median
- Breakdown by condition
- Average seller feedback

## Examples

### "What's the cheapest RTX 6000 under $7500?"
```bash
./ebay_query.py cheapest "RTX 6000 Blackwell" 7500
```

### "Show me the top 5 best deals under $7500 with good sellers"
```bash
./ebay_query.py list "RTX 6000 Blackwell" 7500 --limit 5 --sort price --min-feedback 1000
```

### "What's the price distribution for RTX 6000?"
```bash
./ebay_query.py stats "RTX 6000 Blackwell"
```

### "Get all listings under $2000"
```bash
./ebay_query.py list "RTX 6000 Blackwell" 2000 --limit 20
```

## Features

- **No caching** — Fresh results every time
- **Smart filtering:**
  - Excludes "for parts", "broken", "as is"
  - Filters by seller feedback score
  - Filters by price cap
  - By condition (New, Used, Refurbished, etc.)
- **Sorting:**
  - By price (cheapest first)
  - By feedback (best sellers first)
  - By condition
- **Statistics:**
  - Price range, average, median
  - Condition breakdown
  - Seller reputation metrics

## How to Use for Your Queries

Instead of hardcoding targets in the monitor, use `ebay_query.py` to ask ad-hoc questions:

**Example workflow:**
1. Morning: `./ebay_query.py cheapest "RTX 6000" 7500` — see current market
2. Afternoon: `./ebay_query.py stats "RTX 6000"` — check price trends
3. Before buying: `./ebay_query.py list "RTX 6000" 5000 --min-feedback 2000` — find safe deals

## Technical Notes

- **Live API calls** — no caching (unlike the monitor)
- **eBay token auto-refresh** — handled transparently
- **Error handling** — gracefully reports API/network issues
- **JSON search mode** — raw results: `./ebay_query.py search "query" [limit]`
