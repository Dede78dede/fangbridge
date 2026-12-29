# Fase242 — WebUI W1 read-only, solo PC

Data: 2026-12-28. Gate operator: «Web UI solo per PC», W1 read-only
approvata; niente remoto/LAN/mobile/chat/esecuzione. Piano verificato:
analisi 241 (documento esterno verificato contro repo: la webui legacy
non era da accendere, era da disarmare).

## Cosa e'

Control plane di sola osservazione, complemento alla superficie chat
primaria `codewhale web` (127.0.0.1:7878, invariata). Nuovo entrypoint
`src/fangbridge/webui/readonly.py`, **solo stdlib**
(`http.server.ThreadingHTTPServer`): fastapi/uvicorn non installati e
non installati ora, core `dependencies=[]` rispettato. Il legacy
`webui/server.py` (16 POST: chat/exec/set-key senza auth) resta
**excluded e non importato**. Nuovo componente `webui-readonly` **shadow**
(W1 read-only solo PC) + entry catalogo omonima; legacy `webui` resta excluded.
One-in-one-out: nessun residente nuovo (avvio manuale opt-in, nessun
daemon/timer/systemd); textual/telegram non toccati.

## Uso (operator, sul PC)

```bash
cd ~/.deepseek && scripts/fang-webui-readonly
```

Stampa l'URL locale con token di bootstrap, es.
`http://127.0.0.1:8787/?token=...`: aprilo nel browser **di questo
PC**; il server imposta cookie HttpOnly SameSite=Strict e redirige a
`/` pulito (token fuori dall'URL). Ctrl+C per spegnere. Porta
alternativa loopback: `scripts/fang-webui-readonly --port 8788`
(l'host non e' configurabile: 127.0.0.1 hardcoded).

## Rotte (solo GET/HEAD; POST/PUT/DELETE/PATCH → 405)

| Rotta | Contenuto |
|---|---|
| `/` | cockpit HTML server-rendered (HTMX vendored, zero CDN) |
| `/static/htmx.min.js` | asset vendored esistente |
| `/fragment/capabilities?q=` | frammento HTMX, max 3 card, escape HTML |
| `/api/health` | versione, uptime, PSS processo, disarmato, safe-mode |
| `/api/capabilities?q=` | max 3 card da tool-catalog + component-state (cache mtime; excluded/blocked mai suggeriti) |
| `/api/budget` | aggregati ledger unico `mode=ro` |
| `/api/outcomes` | aggregati outcome per esperimento/variante/classe |
| `/api/executor/admissions` | conteggi decisioni/outcome/reservations lazy-executor `mode=ro`, o non-disponibile dichiarato |
| `/events` | SSE heartbeat + conteggi aggregati (`?once=1` per probe) |
| `/api/audit` | conteggi in memoria: avvii, auth negate, metodi/host rifiutati |

## Sicurezza

- Bind **127.0.0.1 hardcoded**, nessun override host possibile.
- Auth: token bearer `Authorization` per `/api/*`; browser via
  bootstrap monouso `?token=` solo su `/` → cookie HttpOnly
  SameSite=Strict → redirect pulito. Token file
  `~/.local/state/fangbridge/webui-readonly/token` (dir 700, file 600,
  creato al primo avvio: **unica scrittura ammessa**; zero scritture
  stato/dati, ledger aperti `mode=ro` + `query_only`, mai il
  costruttore `UnifiedLedger` che creerebbe/scriverebbe).
- Host header check anti DNS-rebinding (solo `127.0.0.1:porta` /
  `localhost:porta`), Origin/Referer check se presenti (solo loopback).
- CSP `default-src 'self'`, `X-Content-Type-Options: nosniff`,
  `Cache-Control: no-store`, `Referrer-Policy: no-referrer`, escape
  HTML ovunque, log HTTP disattivati (la query bootstrap contiene il
  token: non finisce in nessun log).
- Mai renderizzati prompt, output modelli, chiavi, path segreti, dati
  INTERNAL grezzi: solo aggregati/conteggi/stati catalogo.

## Limiti onesti

- Safe-mode: nessuno stato persistito leggibile esiste; `/api/health`
  dichiara `safe_mode: null` e W1 disarmato per costruzione.
- Budget/outcome: aggregati dal ledger unico esistente (nessun secondo
  store); se il ledger manca, `available: false` dichiarato.
- PSS: misurato dal processo stesso (`/proc/self/smaps_rollup`);
  valore reale registrato a verifica Fase242, tetto osservabile
  150 MiB (Fase227) da confrontare, non assunto.
- Manifest/arm/TTL inerte: fatti in W2 Fase255 (doc255). Niente
  memoria FTS5/kill switch: eventuale W3 separata con gate operator.
  Niente TLS: loopback HTTP + token, solo PC.

## Rollback

Ctrl+C / spegni il processo: nessun dato scritto da ripulire (resta
solo il token file 600, rimovibile a mano). Per tornare indietro
formalmente: `webui-readonly` shadow → excluded in
`config/component-state.json` + COESIONE.md, entry catalogo rimossa.
Il legacy `server.py` non e' stato toccato in nessuna direzione.

## Verifica Fase242 (local-host, 2026-12-28)

Avvio reale `scripts/fang-webui-readonly`: bind `127.0.0.1:8787`
(solo loopback in `ss`), token file 600 / dir 700, health 200 con
token e 401 senza, capabilities max3 reali, budget/outcome/executor
aggregati dal ledger vero (161 outcome, critici 0), POST 405, Host
rebinding 403, cockpit/htmx/SSE 200. **PSS misurato: 18,2 MiB**
(`smaps_rollup`, processo caldo dopo le probe) — molto sotto il tetto
osservabile 150 MiB Fase227 e sotto i 30 MiB dichiarati in catalogo.
Server spento a fine verifica, porta libera. Test ermetici
`tests/test_webui_readonly.py` 12/12 + cohesion/discoverability/
manifest verdi, leak-scan 0 hit.
