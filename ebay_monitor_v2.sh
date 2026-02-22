#!/bin/bash
# eBay Monitor v2 — improved resilience + error handling + retry logic
set -euo pipefail

WORKDIR="$(cd "$(dirname "$0")" && pwd)"
CACHE_DIR="$HOME/.openclaw/ebay_cache"
CONFIG_FILE="${WORKDIR}/ebay_monitor_targets.json"
LOGFILE="${WORKDIR}/ebay_monitor_v2.log"

mkdir -p "$CACHE_DIR"

# Load config
if [ ! -f "$CONFIG_FILE" ]; then
  echo "Error: config not found at $CONFIG_FILE" >&2
  exit 1
fi

# Parse settings
SEARCH_LIMIT=$(jq -r '.settings.searchLimit // 50' "$CONFIG_FILE")
RETRY_ATTEMPTS=$(jq -r '.settings.retryAttempts // 3' "$CONFIG_FILE")
RETRY_DELAY=$(jq -r '.settings.retryDelaySeconds // 2' "$CONFIG_FILE")

# Helper: log with timestamp
log_msg() {
  echo "[$(date -Is)] $*" | tee -a "$LOGFILE"
}

log_msg "=== eBay monitor v2 starting ==="

NEW_DEALS=()
TOTAL_ERRORS=0

# Helper: retry a command
retry_cmd() {
  local cmd=("$@")
  local attempt=1
  
  while [ $attempt -le "$RETRY_ATTEMPTS" ]; do
    log_msg "[retry $attempt/$RETRY_ATTEMPTS] Running: ${cmd[0]} ${cmd[1]}"
    
    if "${cmd[@]}"; then
      return 0
    fi
    
    if [ $attempt -lt "$RETRY_ATTEMPTS" ]; then
      log_msg "[retry] Waiting ${RETRY_DELAY}s before retry..."
      sleep "$RETRY_DELAY"
    fi
    attempt=$((attempt + 1))
  done
  
  log_msg "[ERROR] Command failed after $RETRY_ATTEMPTS attempts: ${cmd[0]}"
  return 1
}

# Helper: normalize item
compact_item() {
  jq -c '{itemId: (.itemId // .legacyItemId), title: .title, price: (.price.value | tonumber), currency: .price.currency, shipping: (((.shippingOptions[0].shippingCost.value // "0.00") | tonumber) // 0), seller: (.seller.username // ""), sellerFeedbackScore: (.seller.feedbackScore // 0), condition: .condition, url: .itemWebUrl}' 2>/dev/null
}

# Process each target from config
jq -r '.targets[] | select(.enabled == true) | @json' "$CONFIG_FILE" | while read -r target_json; do
  target=$(jq -c '.' <<<"$target_json")
  query=$(echo "$target" | jq -r '.query')
  max_price=$(echo "$target" | jq -r '.maxPrice')
  min_feedback=$(echo "$target" | jq -r '.minFeedback // 100')
  
  log_msg "Processing target: '$query' (max \$$max_price)"
  
  # Cache key
  key=$(echo "$query" | tr ' ' '_' | tr -cd '[:alnum:]_')
  cache_file="$CACHE_DIR/${key}.json"
  
  # Search with retry
  out_file=$(mktemp)
  trap "rm -f $out_file $out_file.items" EXIT
  
  if ! retry_cmd ./ebay_browse.sh search "$query" "$SEARCH_LIMIT" 0 --country=US > "$out_file" 2>&1; then
    log_msg "[ERROR] Failed to search for '$query' after retries"
    TOTAL_ERRORS=$((TOTAL_ERRORS + 1))
    continue
  fi
  
  # Validate JSON
  if ! jq empty "$out_file" 2>/dev/null; then
    log_msg "[ERROR] Invalid JSON response from API for '$query'"
    TOTAL_ERRORS=$((TOTAL_ERRORS + 1))
    continue
  fi
  
  # Check for API errors
  if jq -e '.error' "$out_file" >/dev/null 2>&1; then
    error=$(jq -r '.error' "$out_file")
    log_msg "[ERROR] API error for '$query': $error"
    TOTAL_ERRORS=$((TOTAL_ERRORS + 1))
    continue
  fi
  
  total=$(jq -r '.itemSummaries | length // 0' "$out_file" 2>/dev/null || echo 0)
  log_msg "Found $total results for '$query'"
  
  if [[ "$total" -eq 0 ]]; then
    continue
  fi
  
  # Extract and filter items
  jq -c '.itemSummaries[]?' "$out_file" > "$out_file.items" 2>/dev/null || true
  
  qualifying=()
  while IFS= read -r item; do
    [ -z "$item" ] && continue
    
    # Normalize
    comp=$(printf '%s' "$item" | compact_item) || continue
    price=$(jq -r '.price // 0' <<<"$comp" 2>/dev/null || echo 0)
    ship=$(jq -r '.shipping // 0' <<<"$comp" 2>/dev/null || echo 0)
    total_price=$(awk "BEGIN {printf \"%.2f\", $price + $ship}")
    fb=$(jq -r '.sellerFeedbackScore // 0' <<<"$comp" 2>/dev/null || echo 0)
    title=$(jq -r '.title // ""' <<<"$comp" | tr '[:upper:]' '[:lower:]')
    
    # Apply filters
    if (( $(awk "BEGIN {print ($total_price > $max_price)}") )); then
      continue  # Over price cap
    fi
    
    if [[ "$fb" != "null" && $(awk "BEGIN {print ($fb < $min_feedback)}") -eq 1 ]]; then
      continue  # Low feedback
    fi
    
    if echo "$title" | grep -E -q "for parts|broken|as is|not working"; then
      continue  # Exclude broken items
    fi
    
    qualifying+=("$comp")
  done < "$out_file.items"
  
  log_msg "Qualified ${#qualifying[@]} items from $total results"
  
  # Compare to cache
  if [[ -f "$cache_file" ]]; then
    prev_ids=$(jq -r '.[].itemId' "$cache_file" 2>/dev/null || true)
  else
    prev_ids=""
  fi
  
  # Find NEW deals
  for comp in "${qualifying[@]}"; do
    id=$(jq -r '.itemId' <<<"$comp" 2>/dev/null)
    if [[ -z "$id" || "$id" == "null" ]]; then
      continue
    fi
    if ! echo "$prev_ids" | grep -qx "$id"; then
      NEW_DEALS+=("$comp")
    fi
  done
  
  # Update cache
  if [[ ${#qualifying[@]} -gt 0 ]]; then
    printf '%s\n' "${qualifying[@]}" | jq -s '.' > "$cache_file"
  else
    echo '[]' > "$cache_file"
  fi
  
  rm -f "$out_file" "$out_file.items"
done

# Output results
log_msg "Total new deals: ${#NEW_DEALS[@]}, Errors: $TOTAL_ERRORS"

if [[ ${#NEW_DEALS[@]} -eq 0 ]]; then
  jq -n '{newDeals: [], timestamp: now | strftime("%Y-%m-%dT%H:%M:%SZ"), errors: 0}' 
  log_msg "No new deals found"
  exit 0
fi

# Build output
arr=$(printf '%s\n' "${NEW_DEALS[@]}" | jq -s '.')
alerts=$(jq -c '[.[] | {itemId: .itemId, title: .title, totalPrice: (.price + (.shipping // 0)), currency: .currency, seller: .seller, sellerFeedbackScore: .sellerFeedbackScore, condition: .condition, url: .url}]' <<<"$arr")

count=$(jq -r '. | length' <<< "$alerts")
log_msg "Alerting on $count new deals"

# Send Telegram
openclaw message --channel telegram --message "🔔 eBay watcher: $count new deal(s) found! Check logs for details." 2>/dev/null || log_msg "[WARN] Telegram send failed"

# Output JSON
jq -n --argjson newDeals "$alerts" --arg ts "$(date -u +%Y-%m-%dT%H:%M:%SZ)" --argjson errors "$TOTAL_ERRORS" '{newDeals: $newDeals, timestamp: $ts, errors: $errors}'

log_msg "=== Monitor complete ==="
exit 0
