# Fase255 — WebUI W2 manifest/arm inerte, solo PC

Data: 2026-12-29. Sequenza: Batch D (sentinel/code_agent) bloccato e
**saltato senza toccarlo** — le sue modifiche non committate e la
doc pinning esclusa restano fuori da commit e sync di questa fase.
W1 read-only Fase242 (doc242) resta la base; legacy `webui/server.py`
resta **excluded e non importato**. Nessun residente/default nuovo:
`webui-readonly` resta **shadow**, avvio manuale opt-in solo PC,
bind 127.0.0.1 hardcoded, token esistente invariato.

## Cosa e'

- `GET /api/manifest[?q=]` (auth bearer/cookie esistente): JSON
  deterministico **<=2048 byte** garantito dal builder (card
  troncate, poi rimozione card finche' rientra), `manifest_hash`
  SHA-256 del payload canonico senza hash, conteggi
  catalogo/componenti per stato, regole, max 3 card in allowlist
  **senza campo command** (excluded/blocked mai suggeriti, come W1).
  Legge solo `config/tool-catalog.json` e
  `config/component-state.json`: nessun import Atlas, nessun
  subprocess, nessuna scrittura cache/disco, nessuno stato volatile
  nel manifest (niente timestamp/uptime/arm: a parita' di config i
  byte sono identici). `<>&` escapati come `\uXXXX` nel JSON.
- `POST /api/arm` / `POST /api/disarm`: **inerti**. Stato solo in
  memoria di processo, TTL default 60s, max 120s (fuori range o
  body non conforme = 400), `enabled_actions=[]` in ogni stato:
  armare non abilita nulla, nessun broker, nessuna approvazione
  registrata, zero scritture. Re-arm mentre armato = **409**;
  disarm idempotente; alla scadenza/spegnimento torna disarmato.
  Health riporta `armed` reale ed `enabled_actions=[]`.
- `GET /api/csrf` (auth): emette il token CSRF synchronizer di
  processo (anche meta nel cockpit, bottoni HTMX arm/disarm con
  header `X-CSRF-Token`); mai in manifest/health.

## Difese POST (in ordine)

Host loopback esatto; rate-limit 10 POST arm/disarm per 60s
(oltre = 429 + `Retry-After`); **Origin esatto**
`http://<host-header>` (niente slash/path/null/altra porta);
**Sec-Fetch-Site: same-origin** obbligatorio; auth token esistente
(bearer o cookie SameSite=Strict; se `Authorization` e' presente
deve essere bearer valido); **CSRF synchronizer**
`X-CSRF-Token`; body <=1024 byte, solo `{"ttl_s": int}` JSON.
Altre rotte/metodi: POST fuori arm/disarm = 405 `Allow: GET, HEAD`;
GET/PUT/DELETE su arm/disarm = 405 `Allow: POST`.

Esempio API sul PC (token dal file esistente, mai in chat/log):

```bash
TOKEN=$(cat ~/.local/state/fangbridge/webui-readonly/token)
CSRF=$(curl -s -H "Authorization: Bearer $TOKEN" \
  http://127.0.0.1:8787/api/csrf | python3 -c \
  'import json,sys; print(json.load(sys.stdin)["csrf_token"])')
curl -s -X POST -H "Authorization: Bearer $TOKEN" \
  -H "Origin: http://127.0.0.1:8787" \
  -H "Sec-Fetch-Site: same-origin" -H "X-CSRF-Token: $CSRF" \
  -H "Content-Type: application/json" -d '{"ttl_s":60}' \
  http://127.0.0.1:8787/api/arm
```

## Limiti onesti

Arm inerte per costruzione: e' la prova del canale di controllo
(auth/CSRF/TTL/rate-limit) senza alcun effetto; qualunque azione
reale futura richiede fase e gate separati. Niente TLS (loopback
HTTP + token, solo PC), niente LAN/remoto/mobile/chat/esecuzione,
niente memoria FTS5/kill switch (eventuale W3 separata).

## Conteggi

Catalogo/componenti invariati (stesso id `webui-readonly` shadow,
detail/doc aggiornati a W2; legacy `webui` excluded). Test nuovi
`tests/test_webui_manifest_arm.py` in gate+coverage CI, manifest CI
rigenerato. Numeri esatti e verifica nella chiusura di fase
(commit/CI riportati a operator; questo doc non anticipa esiti).

## Rollback

Ctrl+C: stato arm solo in memoria, nulla da ripulire (resta il
token file 600 W1). Formalmente: `webui-readonly` shadow ->
excluded in `config/component-state.json` + COESIONE.md, entry
catalogo rimossa; rotte W2 spariscono con il processo.
