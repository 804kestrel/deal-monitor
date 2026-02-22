#!/bin/bash
# Scheduled Deal Monitor — Always send summary at 8am & 8pm ET
# Includes eBay (fresh), Amazon (cache), Best Buy, Walmart, Microcenter
# Always reports, even if no deals found.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="/tmp/deal_monitor_scheduled.log"

# Load config
ENV_FILE="$SCRIPT_DIR/.env"
if [[ -f "$ENV_FILE" ]]; then
    export $(grep -v '^#' "$ENV_FILE" | grep -v '^$' | xargs)
fi

# Configuration
EBAY_QUERY="${EBAY_QUERY:-RTX 6000 Blackwell}"
EBAY_MAX_PRICE="${EBAY_MAX_PRICE:-7500}"
AMAZON_QUERY="${AMAZON_QUERY:-RTX 6000}"
AMAZON_MAX_PRICE="${AMAZON_MAX_PRICE:-10000}"
BESTBUY_QUERY="${BESTBUY_QUERY:-RTX 6000}"
BESTBUY_MAX_PRICE="${BESTBUY_MAX_PRICE:-8000}"
WALMART_QUERY="${WALMART_QUERY:-RTX 6000}"
WALMART_MAX_PRICE="${WALMART_MAX_PRICE:-10000}"

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] $*" | tee -a "$LOG_FILE"
}

log_msg "Starting scheduled deal monitor (8am/8pm summary)"

cd "$SCRIPT_DIR"

# Run combined monitor in scheduled mode
python3 combined_deal_monitor.py \
    --mode scheduled \
    --ebay-query "$EBAY_QUERY" \
    --ebay-price "$EBAY_MAX_PRICE" \
    --amazon-query "$AMAZON_QUERY" \
    --amazon-price "$AMAZON_MAX_PRICE" \
    --bestbuy-query "$BESTBUY_QUERY" \
    --bestbuy-price "$BESTBUY_MAX_PRICE" \
    --walmart-query "$WALMART_QUERY" \
    --walmart-price "$WALMART_MAX_PRICE" \
    >> "$LOG_FILE" 2>&1

EXIT_CODE=$?

if [[ $EXIT_CODE -eq 0 ]]; then
    log_msg "Monitor complete (exit code: 0)"
else
    log_msg "Monitor failed (exit code: $EXIT_CODE)"
    exit $EXIT_CODE
fi
