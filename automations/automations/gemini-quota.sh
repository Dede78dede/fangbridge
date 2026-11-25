#!/bin/bash
# FangBridge — Gemini Quota Tracker
set -euo pipefail

TRACKER="$HOME/.deepseek/tmp/gemini-quota.json"
TODAY=$(date +%Y-%m-%d)
MAX_DAILY=500
MAX_RPM=10

mkdir -p "$(dirname "$TRACKER")"
[ ! -f "$TRACKER" ] && echo "{}" > "$TRACKER"

status() {
    python3 -c "
import json
try:
    with open('$TRACKER') as f: data = json.load(f)
    today = '$TODAY'
    if data.get('date') != today:
        print(f'📅 Oggi {today}: 0/{$MAX_DAILY} chiamate (0%)')
    else:
        c = data.get('count', 0)
        t = data.get('tokens', 0)
        pct = (c / $MAX_DAILY) * 100
        remain = $MAX_DAILY - c
        print(f'📅 {today}: {c}/{$MAX_DAILY} chiamate ({pct:.0f}%)')
        print(f'📊 Token: {t:,}  |  Rimanenti: {remain} req')
except Exception as e:
    print(f'Errore: {e}')
"
}

record_call() {
    local tokens="${1:-500}"
    python3 -c "
import json
today = '$TODAY'
count = 0; token_total = 0
try:
    with open('$TRACKER') as f: data = json.load(f)
    if data.get('date') == today:
        count = data.get('count',0); token_total = data.get('tokens',0)
except: pass
count += 1; token_total += $tokens
with open('$TRACKER','w') as f:
    json.dump({'date':today,'count':count,'tokens':token_total}, f)
remain = $MAX_DAILY - count
echo \"Gemini: $count/$MAX_DAILY req — rimanenti: $remain\"
if [ $remain -le 50 ]; then
    notify-send -u critical '⚠️ Gemini Quota' \"$remain richieste rimanenti\" 2>/dev/null || true
fi
"
}

case "${1:-status}" in
    record) record_call "${2:-500}" ;;
    status) status ;;
    reset) echo "{}" > "$TRACKER"; echo "✓ Reset" ;;
    *) echo "Usage: $0 {status|record [tokens]|reset}" ;;
esac
