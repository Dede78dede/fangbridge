# FangBridge Playbook — Procedure Operative
Data: 2026-11-25 | Versione: 1.0

Guida di riferimento per operare e manutenere FangBridge. Procedure testate
in questa sessione, ordinate per frequenza d'uso.

---

## 1. Controlli pre-sessione

```bash
# Preflight rapido (~10s): config, hook, registry, servizi, provider, risorse
python3 ~/.deepseek/mcp-servers/preflight_fangbridge.py

# Test completo (~2min): MCP handshake, funzionalità, chiamata reale provider
python3 ~/.deepseek/mcp-servers/test_fangbridge.py
```

Regola: FAIL nel preflight = correggere prima di iniziare. WARN = procedere
con consapevolezza (servizi opzionali giù, RAM bassa).

## 2. Riavvio servizi background

```bash
# API + ngrok (chat telefono): lo script è idempotente
bash ~/.deepseek/automations/phone_chat_start.sh

# Solo API (se ngrok non serve)
setsid nohup python3 ~/.deepseek/mcp-servers/fangbridge2api.py --port 4201 \
  </dev/null >/tmp/fb_api.log 2>&1 &
```

⚠️ I processi lanciati da exec_shell muoiono col tool call: usare sempre
`setsid` o lo script di avvio.

## 3. Diagnostica errori

```bash
# Registro errori con root-cause analysis (12 categorie)
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"fang_errors","arguments":{}}}' \
  | python3 ~/.deepseek/mcp-servers/fangbridge_meta_router.py

# Health dei server (healthy/degraded/failing + cooldown)
cat ~/.deepseek/data/server_health.json

# Log TUI (ultimo)
ls -t ~/.deepseek/logs/tui-*.log | head -1 | xargs tail -30
```

## 4. Problemi noti e soluzioni (tutti verificati)

| Sintomo | Causa | Fix |
|---|---|---|
| "fail to connect mcp server" | `python3` duplicato in args | `args = ["/path.py"]` non `["python3","/path.py"]` |
| "can't open file 'python3'" | CodeWhale concatena command+args | come sopra (154 entry corrette) |
| reasoning_content 400 | thinking mode + compaction | `reasoning_effort="max"` + `verbatim_window_turns=16` |
| toast rosso a ogni edit | pyright assente | `[lsp] enabled=false` |
| "All free providers exhausted" | rate-limit burst su provider anonimi | attendere cooldown o attivare le 6 slot API-key |
| server NOT_REGISTERED | registry stale dopo fix args | `python3 rebuild_registry.py` |
| hook non scattano | formato legacy `pre_turn` | formato `[[hooks.hooks]]` + `event` |
| porta 4200 occupata | processo openfang | usare :4201 |

## 5. Aggiungere un nuovo server MCP

1. Creare `fangbridge_<nome>.py` in `~/.deepseek/mcp-servers/` con:
   - handler `initialize` + `notifications/*` (obbligatorio per CodeWhale)
   - handler `tools/list` + `tools/call`
   - loop `for line in sys.stdin` con skip dei `None`
2. Registrare in `mcp.json`: `command="python3"`, `args=["/percorso/file.py"]`
   (NON duplicare python3 negli args)
3. Ricostruire il registry: `python3 ~/.deepseek/mcp-servers/rebuild_registry.py`
4. Aggiungere la categoria al Meta-Router (CATEGORIES dict)
5. Test: `preflight_fangbridge.py` + `test_fangbridge.py`

## 6. Aggiungere un provider LLM gratuito

1. Aggiungere l'entry in `PROVIDERS` in `llm_gateway.py`:
   `{"url": "...", "key": os.environ.get("NOME_API_KEY",""), "model": "...",
     "json": True, "pri": 7, "free": True}`
2. Se serve una key: export della variabile d'ambiente (mai hardcode)
3. Verifica: `fang_call "genera una frase"` o il check provider del preflight

## 7. Backup e ripristino

```bash
# Backup telefono (ADB, ~40GB)
python3 -c "import json,subprocess; subprocess.run(['python3','/home/utente/.deepseek/mcp-servers/fangbridge_android.py'],input=json.dumps({'jsonrpc':'2.0','id':1,'method':'tools/call','params':{'name':'phone_backup','arguments':{}}})+chr(10),text=True)"

# File critici da preservare
#   ~/.codewhale/config.toml          (config CodeWhale)
#   ~/.deepseek/mcp.json              (156 server MCP)
#   ~/.deepseek/data/meta_registry.json (registry)
#   ~/.deepseek/data/gateway_usage.json (quote provider)
#   ~/.deepseek/data/memory.db        (memoria Engram, 47MB)
```

## 8. Riferimenti rapidi

- Test suite: `test_fangbridge.py` (12 check, exit 0/1)
- Preflight: `preflight_fangbridge.py` (13 check, ~10s)
- Registry rebuild: `rebuild_registry.py`
- Code review: `~/Scrivania/FangBridge-Code-Review.md`
- Analisi progetti: `~/Scrivania/FangBridge-External-Projects-Analysis.md`
- Stato completo: `~/Scrivania/FangBridge-TUI-Complete.md`
