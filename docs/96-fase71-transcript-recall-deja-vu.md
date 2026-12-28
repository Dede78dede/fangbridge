# 96 — Fase71 transcript recall interno + deja-vu bloccato

Data: 2026-12-24. Decisione operator: integrazione sequenziale Fasi71-76,
Muse diretto, nessun push/live/default, pinning esclusa per sempre.

## Implementato (interno, shadow/offline)

`src/fangbridge/transcript_recall.py` stdlib: indice FTS5/BM25 in memoria
su transcript forniti dal chiamante, con **redazione prima
dell'indicizzazione** (canary, bearer, `sk-`, AIza, token GitHub, AKIA,
private-key block, assegnazioni api_key/token/password/secret). Il testo
grezzo non entra nell'indice; gli snippet restituiti sono gia' redatti.
Nessun transcript reale letto, nessun daemon/MCP/profilo toccato, zero rete.
CLI eval: `scripts/fang-transcript-recall` (solo sintetico).

Eval sintetico deterministico (60 doc, 10 topic/query gold, canary ogni
10 doc, `tests/test_fase71_transcript_recall.py`): hit@5 e leak misurati
su local-host, vedi sezione Verifica. Baseline staging senza redazione perdeva
il canary in 1 query su 10: la redazione a index-time chiude quel leak
per costruzione, non per filtro in uscita.

## deja-vu esterno: BLOCKED_NOT_ENABLED

Audit fonti primarie staging 2026-12-24: vshulcz/deja-vu MIT, commit
`4ca8d1f436eaae3103004ce87e24b36d587deb35`, release v0.26.2/v0.26.3 da
pinnare; MCP stdio 1 tool multiplexato, schema ~477 token [claim
upstream]; redazione index-time [claim upstream]; rete solo update/sync/
embed configurati, disattivabile `DEJA_OFFLINE=1 DEJA_NO_UPDATE_NOTICE=1
DEJA_EMBED_OFF=1`. Hash asset release non ottenuti: **nessun download
autorizzato**, tool assente su local-host (verificato).

`DejaAdapter` resta `BLOCKED_NOT_ENABLED` finche' operator non autorizza
download pinnato e registrazione SHA-256: richiede
`FANGBRIDGE_EVAL_ALLOW_EXTERNAL=1` **e** `FANGBRIDGE_DEJA_PINNED_SHA256`
uguale all'hash del binario (mismatch = `BLOCKED_HASH_MISMATCH`). Mai
`deja install --auto` (scrive MCP/hooks/guidance e indicizza transcript
reali), mai `curl|sh`/`@latest`. Eval reale futura: HOME isolata, store
sintetico, env offline, misura hit@5/leak canary/RSS/schema tools/list
contro questa baseline interna; wiring solo se batte baseline con zero
leak e gate operator.

## Verifica

local-host 2026-12-24: unittest mirati 5 passed; eval hit@5 1.0 (10/10),
canary leak 0 query, canary assente da indice memorizzato, 0.329 ms/query,
redazioni canary 6 + assignment 6; deja-vu BLOCKED_NOT_ENABLED (assente su
local-host). Secret scan diff: 0 segreti reali (solo canary sintetico dichiarato).
Rollback: revert commit Fase71; nessun dato persistente.

## Gate operator aperti

Download pinnato deja-vu + hash (versione da scegliere v0.26.2/v0.26.3 o
successiva pinnata) per eval reale; eventuale ingestione transcript reali
nell'indice interno (classe dati INTERNAL, retention) non attivata.
