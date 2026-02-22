#!/bin/bash
# eBay Hourly Monitor — Only alert if deals found
# Runs hourly (9am-11pm ET). Calls combined_deal_monitor in hourly mode.
# Only sends Telegram if eBay finds products matching criteria.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_FILE="/tmp/ebay_hourly_monitor.log"

# Load config (optional)
ENV_FILE="$SCRIPT_DIR/.env"
if [[ -f "$ENV_FILE" ]]; then
    export $(grep -v '^#' "$ENV_FILE" | grep -v '^$' | xargs)
fi

# Configuration (can be overridden by .env)
EBAY_QUERY="${EBAY_QUERY:-RTX 6000 Blackwell}"
EBAY_MAX_PRICE="${EBAY_MAX_PRICE:-7500}"

log_msg() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S %Z')] $*" | tee -a "$LOG_FILE"
}

log_msg "Starting hourly eBay monitor"
log_msg "Query: $EBAY_QUERY | Max Price: \$$EBAY_MAX_PRICE"

cd "$SCRIPT_DIR"

# Run combined monitor in hourly mode (eBay only, deals-only alert)
python3 combined_deal_monitor.py \
    --mode hourly \
    --ebay-only \
    --ebay-query "$EBAY_QUERY" \
    --ebay-price "$EBAY_MAX_PRICE" \
    >> "$LOG_FILE" 2>&1

EXIT_CODE=$?

if [[ $EXIT_CODE -eq 0 ]]; then
    log_msg "Monitor complete (exit code: 0)"
else
    log_msg "Monitor failed (exit code: $EXIT_CODE)"
    exit $EXIT_CODE
fi
