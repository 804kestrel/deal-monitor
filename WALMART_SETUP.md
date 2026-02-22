# Walmart API Setup Guide

## Overview

Walmart has a **free public Product API** for searching products. Unlike Newegg, it's straightforward.

**Endpoint:** `https://api.walmart.com/v1/search`
**Auth:** API Key (free, instant)
**Rate Limit:** 1,000 requests/hour (free tier)
**Documentation:** https://developer.walmart.com

---

## Step 1: Get API Key

### Online signup (5 minutes)

1. Go to https://developer.walmart.com/home
2. Click **"Sign In / Register"** → Create account
3. Verify email
4. Go to your dashboard
5. Create a new **"New Application"**
   - Name: "Deal Monitor"
   - Category: "Search API"
6. Copy your **API Key**
7. Paste into `.env`:
   ```bash
   WALMART_API_KEY=your_key_here
   ```

---

## Step 2: Build Query Tool

We'll create `walmart_query.py` with same interface as others:

```bash
./walmart_query.py search "RTX 6000" 10000 --limit 20 --sort price
./walmart_query.py cheapest "RTX 6000" 10000
./walmart_query.py stats "RTX 6000"
```

---

## Step 3: API Reference

### Search Endpoint

```bash
GET https://api.walmart.com/v1/search
  ?query=RTX%206000
  &pageSize=20
  &sort=price
  &apiKey=YOUR_KEY
```

### Response Format

```json
{
  "items": [
    {
      "name": "NVIDIA RTX 6000...",
      "salePrice": 2499.99,
      "msrp": 3000,
      "regularPrice": 3000,
      "rating": 4.5,
      "numReviews": 127,
      "inStock": true,
      "url": "https://walmart.com/product/...",
      "productId": "123456789"
    }
  ],
  "totalResults": 45
}
```

### Sorting Options

- `price` — low to high
- `price_reverse` — high to low
- `rating` — highest rated
- `best_seller` — bestselling first
- `new` — newest first

---

## Step 4: Rate Limits & Optimization

**Free tier:** 1,000 requests/hour
- At 20 products per request = 20,000 products/hour
- Safe for hourly monitoring (1-2 requests per cycle)

**Cost:** $0/month (free forever)

---

## Implementation

I'll build `walmart_query.py` now with:
- Search with filters (price, rating, in-stock)
- Cheapest finder
- Statistics
- Integration into combined monitor

---

## Known Limitations

⚠️ **GPU availability:** Walmart's tech selection varies by region and time
⚠️ **Enterprise models:** RTX 6000 Blackwell is enterprise; Walmart may have limited stock
⚠️ **Pricing volatility:** Walmart prices fluctuate frequently (changes within hours)
✅ **Official API:** Reliable, no scraping needed
✅ **Free forever:** No deprecation risk

---

## Next Steps

1. Get your API key from https://developer.walmart.com
2. Paste into `.env`:
   ```bash
   WALMART_API_KEY=your_key
   ```
3. I'll build `walmart_query.py`
4. Integrate into combined monitor
5. Test with your first hourly run at 8am

Ready to generate your Walmart API key and add it to .env?
