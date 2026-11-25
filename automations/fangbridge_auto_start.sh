#!/bin/bash
# FangBridge Auto-Start — Avvia tutti i servizi background all'inizio di ogni turno TUI.
# Chiamato dal pre-turn hook o all'avvio del sistema.
set -e

BASE="$HOME/.deepseek"
LOG="$BASE/logs/auto_start.log"
mkdir -p "$BASE/logs"

echo "[$(date '+%H:%M:%S')] FangBridge Auto-Start" >> "$LOG"

# ═══ 1. Verifica Ollama ═══
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "  ✅ Ollama online" >> "$LOG"
else
    echo "  ⚠️ Ollama offline — avvio..." >> "$LOG"
    nohup ollama serve > /dev/null 2>&1 &
    sleep 2
fi

# ═══ 2. Avvia servizi background ═══
SERVICES=(
    "$BASE/mcp-servers/fangbridge_self_healing.py"
    "$BASE/mcp-servers/fangbridge_sentinel.py"
    "$BASE/mcp-servers/fangbridge_background_launcher.py"
)

for srv in "${SERVICES[@]}"; do
    if [ -f "$srv" ]; then
        python3 "$srv" &
        echo "  ✅ Started: $(basename $srv)" >> "$LOG"
    else
        echo "  ⚠️ Missing: $(basename $srv)" >> "$LOG"
    fi
done

# ═══ 3. Avvia CodeWhale Analyst (8h loop) ═══
if command -v codewhale &> /dev/null; then
    nohup python3 "$BASE/mcp-servers/fangbridge_codewhale_analyst.py" > "$BASE/logs/codewhale_analyst.log" 2>&1 &
    echo "  ✅ CodeWhale Analyst started" >> "$LOG"
fi

# ═══ 4. Verifica Engram ═══
if curl -s http://localhost:7437/search?q=test > /dev/null 2>&1; then
    echo "  ✅ Engram HTTP :7437" >> "$LOG"
else
    echo "  ⚠️ Engram offline" >> "$LOG"
fi

# ═══ 5. Genera briefing iniziale ═══
if [ -f "$BASE/mcp-servers/fangbridge_turn_briefing.py" ]; then
    python3 "$BASE/mcp-servers/fangbridge_turn_briefing.py" > "$BASE/data/turn_briefing.json" 2>/dev/null || true
    echo "  ✅ Turn briefing generated" >> "$LOG"
fi

echo "[$(date '+%H:%M:%S')] Auto-Start complete" >> "$LOG"
