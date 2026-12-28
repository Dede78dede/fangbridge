# 243 — Snapshot public-apis in quarantena offline

Decisione operator 2026-12-28: snapshot API quarantena (report 242).
Stato: **shadow**, catalogo discovery offline, nessuna attivazione.

## Snapshot pinnato

- Sorgente: `public-apis/public-apis` (MIT, notice in
  `data/quarantine/public-apis/LICENSE.upstream`)
- Commit: `549fabe7ae8938968e2fe3786e621fd1a1ce77ff` (2026-12-27)
- File: `data/quarantine/public-apis/README.snapshot.md`, 463.307 byte
- SHA-256: `39286a167b1c3ae2963631a9acdb191dc2c251fb37482c2015d37959782738ef`
- Manifest: `config/public-apis-manifest.json` (pin, hash, conteggi, policy)

Conteggi dal parser (mai dal dichiarato): 51 categorie, 2.856 righe,
**2.844 voci uniche**, 12 duplicati fusi (8 conflitti Auth/HTTPS/CORS,
vince prima occorrenza), 0 righe non parsate, 41 voci marketplace
flaggate, 1.313 con `Auth=No` + `HTTPS=Yes`.
Escluse a ingestione: **136 righe** sezioni sponsor `APILayer APIs` e
promo `MCP Servers`. Parametri tracking (`utm_*`, `fpr`, `ref`) rimossi
dagli URL; deduplica per URL canonico.

## Uso offline

```bash
scripts/fang-public-apis status
scripts/fang-public-apis verify          # hash+conteggi vs manifest
scripts/fang-public-apis build           # indice FTS5 fuori repo 600
scripts/fang-public-apis search "weather forecast" --limit 10
scripts/fang-public-apis search "cat facts" --auth No --https Yes
scripts/fang-public-apis gate "open weather"   # checklist, non attiva
```

Indice: `~/.local/state/fangbridge/public-apis/index.sqlite3` (dir 700,
file 600, rebuild atomico solo se hash snapshot cambia). Ricerca
FTS5/BM25 locale, **zero rete a query-time**: il modulo non importa
socket/urllib.request (test dedicato). Nessuna API elencata viene
chiamata, nessun link seguito, nessun account creato.

## Gate attivazione per-item

Una voce del catalogo e solo un candidato. Per usarla, in ordine:
docs ufficiali provider (free tier reale), carta richiesta? (stop salvo
deroga operator), eleggibilita EU/IT e privacy/training, rate limit/ToS,
registrazione e chiave solo operator in secrets store 600, adapter shadow
**PUBLIC only** con caps/breaker/ledger. Mai INTERNAL/SECRET/PII.
`Auth=No`+`HTTPS=Yes` e il sottoinsieme a frizione zero da privilegiare,
ma resta da verificare per-item: "free" nella lista non garantisce
gratis ne senza account.

## Aggiornamento snapshot

Mai automatico. Nuovo snapshot = passo manuale approvato operator:
fetch README+LICENSE a commit preciso, diff voci aggiunte/rimosse,
rigenerazione manifest (pin/hash/conteggi), verify, test, commit.
Rollback: `git revert` del commit snapshot; indice si ricostruisce
dall'hash nel manifest. Le altre liste del report 242 restano scartate
(deinoshub/ainewfeed/tonnyl) o secondaria non ingerita
(public-api-lists upstream, solo cross-check futuro con gate).
