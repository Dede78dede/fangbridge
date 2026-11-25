#!/bin/bash
# FangBridge — AI Router Intelligente
# Decide se usare DeepSeek o Gemini in base al task
set -euo pipefail

MODEL="${1:-auto}"
TASK="${2:-}"
PROMPT="${3:-}"

# Stima tipo task dal prompt
detect_task() {
    local prompt="$1"
    if echo "$prompt" | grep -qiE "immagine|image|foto|photo|visivo|vedi|vedere"; then
        echo "vision"
    elif echo "$prompt" | grep -qiE "cerca|search|ricerca|trova|find|web"; then
        echo "search"
    elif echo "$prompt" | grep -qiE "codice|code|programma|script|debug|fix|error"; then
        echo "code"
    elif echo "$prompt" | grep -qiE "ragiona|reason|analizza|analisi|complesso"; then
        echo "reasoning"
    else
        echo "general"
    fi
}

# Scegli provider ottimale
choose_provider() {
    local task="$1"
    local quota_left
    quota_left=$(bash "$HOME/.deepseek/automations/automations/gemini-quota.sh" status 2>/dev/null | grep "Rimanenti" | awk '{print $2}')
    [ -z "$quota_left" ] && quota_left=500
    
    case "$task" in
        vision|search)
            if [ "$quota_left" -gt 50 ]; then
                echo "gemini"  # Gemini è migliore per immagini e ricerca (grounding)
            else
                echo "deepseek"
            fi
            ;;
        code|reasoning)
            echo "deepseek"  # DeepSeek migliore per codice e ragionamento
            ;;
        general)
            if [ "$quota_left" -gt 200 ]; then
                echo "gemini"  # Usa Gemini per task generali finché c'è quota
            else
                echo "deepseek"
            fi
            ;;
    esac
}

# Stima costo
estimate_cost() {
    local provider="$1"
    local prompt="$2"
    local chars=$(echo "$prompt" | wc -c)
    local tokens=$((chars / 4))
    
    if [ "$provider" = "gemini" ]; then
        echo "💰 Gratis (free tier) — ~$tokens token"
    else
        # DeepSeek: ~$0.14/M input
        local cost=$(python3 -c "print(f'{(($tokens / 1000000) * 0.14):.5f}')")
        echo "💰 DeepSeek: ~\$$cost — ~$tokens token"
    fi
}

# Main
if [ -z "$PROMPT" ]; then
    echo "Usage: $0 [auto|gemini|deepseek] \"task description\" \"prompt\""
    echo ""
    echo "Esempi:"
    echo "  $0 auto \"\" \"Descrivi questa immagine\""
    echo "  $0 gemini \"\" \"Search for latest AI news\""
    exit 0
fi

TASK_TYPE=$(detect_task "$PROMPT")

if [ "$MODEL" = "auto" ]; then
    CHOSEN=$(choose_provider "$TASK_TYPE")
else
    CHOSEN="$MODEL"
fi

COST=$(estimate_cost "$CHOSEN" "$PROMPT")

echo "╔══════════════════════════════════╗"
echo "║  FangBridge AI Router           ║"
echo "╠══════════════════════════════════╣"
echo "║ Task:   $TASK_TYPE"
echo "║ Model:  $CHOSEN"
echo "║ $COST"
echo "║ Quota:  $(bash "$HOME/.deepseek/automations/automations/gemini-quota.sh" status 2>/dev/null | head -1)"
echo "╚══════════════════════════════════╝"
echo ""

case "$CHOSEN" in
    gemini)
        bash "$HOME/.deepseek/automations/automations/gemini-call.sh" call "$PROMPT"
        ;;
    deepseek)
        echo "[DeepSeek] Prompt: ${PROMPT:0:100}..."
        echo "(usa OpenFang MCP agent_send per chiamare DeepSeek)"
        ;;
esac
