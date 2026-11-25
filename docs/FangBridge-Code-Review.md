# FangBridge — Code Review (Revisione Codice)
Data: 2026-11-25 | Ambito: core + MCP servers (154 file)

## Sintesi

Architettura solida e funzionante (test 12/12, €0, servizi up). I problemi sono
sistemici, non funzionali: duplicazione massiva del boilerplate MCP e gestione
errori silenziosa. Nessun problema di sicurezza critico trovato.

## Antipattern rilevati (per gravità)

### P0 — La classe di bug dell'handshake MCP
- **Fatto**: solo 1-2 dei 154 server implementa `initialize`/`notifications` —
  la causa dei due "fail to connect" fixati in questa sessione.
- **Rischio**: ogni server che verrà abilitato nel TUI fallirà allo stesso modo.
- **Fix sistemico**: modulo condiviso (vedi Idee #3).

### P1 — Duplicazione massiva del boilerplate
- 105 server ripetono lo stesso loop `for line in sys.stdin` + `handle()` +
  `tools/list` + `tools/call` (~30-40 righe identiche ciascuno = ~3.500 righe
  duplicate). Ogni bug di protocollo va fixato 105 volte (lo abbiamo visto).
- **Fix**: `fang_mcp_common.py` con `serve(handle)` + registrazione tool.

### P1 — `shell=True` nel gateway (llm_gateway.py:246, :390)
- `subprocess.run("free -h|grep Mem|awk ...", shell=True)` nelle local-router
  rules. Non è injection (input non utente), ma viola best practice.
- **Fix**: `subprocess.run(["free","-h"])` + parsing Python, o `shutil.disk_usage`.

### P1 — Doppio conteggio quote (`_track_usage`)
- `smart_free_first` chiama `_track_usage(key)` e poi `call_cloud` lo richiama:
  ogni chiamata riuscita consuma 2 unità di quota. Oggi irrilevante (quote alte),
  ma distorce le metriche e anticiperà l'esaurimento con i provider a quota bassa.
- **Fix**: una sola chiamata — spostare il check in `call_cloud` e rimuoverlo
  da `smart_free_first`, o viceversa.

### P2 — 120 file con `except:` / `except Exception:` silenziosi
- Accettabile per server MCP (non devono mai crashare), ma `except: pass`
  nasconde bug reali. Miglioramento: instradare le eccezioni verso
  `fangbridge_error_analyzer` (già pronto) invece di scartarle.

### P2 — Timeout fissi sparsi nel codice
- Valori magici (45/60/70s) nel fang_recursive, 4→10s nel registry scan.
  Miglioramento: costanti nominali a inizio modulo.

## Pattern di design corretti (da mantenere)

- **Degradazione progressiva** (MCV, fang_recursive): fallback a livelli
  invece di fail hard — pattern esemplare
- **Retry con backoff** nella sintesi: 3 tentativi con sleep
- **Health-aware routing**: cooldown 5 min dopo 3 fallimenti
- **Error analysis centralizzata**: 12 categorie con root cause
- **Steering hook difensivo**: exit 0 garantito, mai blocca l'utente
- **Stagger dei thread**: distribuzione del burst sui rate-limit
- **Sicurezza**: nessuna API key hardcoded nei file core (post-leak RAG)

## Stato risorse (contesto revisione)

- RAM: 861 MB disponibili (in miglioramento rispetto ai 248 MB precedenti)
- Disco: 54 GB liberi (51% usato)
