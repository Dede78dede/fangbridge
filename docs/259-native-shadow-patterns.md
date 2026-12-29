# Fase259 — Miglioramenti nativi shadow deterministici locali

Data: 2026-12-29. Approvazione operator: causal edges ledger, failure-fix
verificato FTS5, context settlement hash/receipt, audit prefisso
byte-stabile + verifier ladder, ricerca dinamica per bisogno sulle
sessioni read-only con filtri/scadenza. Stato: **shadow** deterministico
locale zero-token, stdlib soltanto, nessuna rete/modello/daemon, nessun
live/default/core-lite invariato, nessuna promozione o auto-apply.
INTERNAL resta locale; SECRET è rifiutato in ogni superficie (mai
hashato, mai indicizzato, mai riecheggiato). Batch D sentinel/code_agent,
pinning e `browseruse_sandbox.py` restano fuori da questa fase.

Modulo `src/fangbridge/native_shadow.py`, CLI `scripts/fang-native-shadow`,
config dichiarativa `config/native-shadow.json`. I sottocomandi `apply`
e `promote` esistono solo per rifiutare in modo esplicito (exit 2).

## 1. Causal edges ledger (`causal-append|causal-verify|causal-query`)

Ledger JSONL append-only fuori repo (file 0600, parent 0700, lock
`flock`, fsync). Ogni record: `seq`, `prev_hash`, `edge_id` (hash16 di
source/target/relazione/evidenza/created_at), `record_hash` sha256
canonico. Relazioni tipizzate: causes, enables, blocks, fixes,
regresses, verifies, invalidates, supersedes, depends_on, derived_from,
contradicts, supports. Evidenza obbligatoria (kind test/commit/doc/
outcome/observation + ref, sha256 opzionale), confidence in (0,1],
data_class public/internal, nota max 280 senza segreto-like.

Fail-closed: self-loop, duplicato, ciclo sulle relazioni acicliche
(causes/enables/blocks/fixes/supersedes/depends_on/derived_from),
chain manomessa (append rifiutato, mai riparazione silenziosa),
timestamp futuro, auto-apply. Nessuna API update/delete: correggere =
append di un edge `invalidates`/`supersedes`. Query read-only per
source/target/relazione, limit 1-200, ordinamento deterministico.

## 2. Failure-fix verificato FTS5 (`failure-add|failure-search`)

Entra nell'indice solo `status=verified` con evidenza completa: test
`result=passed`, `test_ref` senza metacaratteri shell, sha256 o commit,
`verified_at_epoch` non futuro, `verifier_id`. Failed/skipped/proposed,
evidenza mancante, segreto-like, SECRET, auto-apply: rifiutati e mai
indicizzati. Store SQLite locale fuori repo (0600) con FTS5; stesso
`failure_id` con contenuto diverso = rifiuto (nessuna sovrascrittura
silenziosa), identico = duplicato idempotente.

Ricerca BM25 locale con filtri tag/data_class, `max_age_days` default
180: stale escluso di default e contato (`stale_excluded`), visibile
solo con `--include-stale` e marcato `stale=true`. Risultati redatti,
`suggestion_only=true`, `auto_apply=false`, gate operator per applicare.

## 3. Context settlement hash/receipt (`settlement|settlement-verify`)

Receipt deterministico del contesto: per item solo id, kind
(instruction/skill/tool-schema/memory/doc/outcome/dynamic), data_class,
sha256, byte, token stimati (byte/4), source_ref/version/scadenza se
dichiarati. **Mai contenuto** nel receipt; SECRET rifiutato prima
dell'hash (un hash di segreto è già una fuga), segreto-like nel
contenuto rifiutato. Input ammesso anche come solo sha256+byte
dichiarati, con mismatch rifiutato.

`receipt_id` = hash canonico di policy+item ordinati (timestamp fuori:
stesso contesto, stesso receipt); `set_hash_sorted` per confronto
insiemistico. Verdetti: `settled`, `stale` (item scaduti elencati),
`over-budget` (oltre `max_est_tokens`, nessuna troncatura automatica).
Duplicati di hash e source_ref mancanti dichiarati. Verify ricalcola e
riporta mismatched/missing/added per id, senza contenuti.

## 4. Prefix audit byte-stabile + verifier ladder (`prefix-audit|prefix-compare|ladder`)

Audit per segmento (system/instructions/tools/skills/memory/dynamic):
sha256, hash cumulativo a ogni confine, byte stabili vs dynamic,
rapporto stabile. Finding redatti (id/kind/conteggi, mai testo):
valori volatili nel prefisso stabile (timestamp/date ISO, uuid, epoch,
session-id, path home/tmp), segmento stabile dopo dynamic (bust cache
a ogni turno), byte non canonici (CRLF/BOM/trailing whitespace/newline
finale) con hash della forma canonica proposta ma mai applicata,
segmenti vuoti. `prefix-compare`: primo byte divergente, segmento,
byte comuni e riuso cache stimato.

Verifier ladder L0 schema-sintassi, L1 check deterministici, L2 test
locali, L3 outcome shadow, L4 gate operator. Conta solo il prefisso
contiguo di evidenza `passed` e fresca (TTL per livello: 30/30/30/90/
365 giorni, dichiarabile); skipped/stale/failed non sono passed, un
gap blocca i livelli superiori anche se presenti. Output:
`highest_contiguous_passed`, `blocked_at`, `next_level`,
`promotion_allowed=false` sempre: la scala consiglia, non promuove.

## 5. Dynamic need search sessioni (`need-search`)

Ricerca per bisogno sulle sessioni, **read-only**: sorgente JSONL
aperta in sola lettura, hash sha256 verificato prima/dopo
(`source_unchanged`), nomi file segreto rifiutati, limiti dimensione/
record. Espansione sinonimi deterministica e dichiarata (memoria↔
memory/engram, errore↔failure/fix, provider↔crediti/quota, cache↔
prefisso, …), nessun modello. Indice FTS5 in-memory costruito su testo
già redatto; sessioni SECRET escluse e contate, mai indicizzate.

Filtri: tag, status, data_class (secret rifiutata come filtro),
since/until (intervallo invertito rifiutato), limit 1-10. Scadenza:
`expires_at_epoch` passato o età oltre TTL (default 90 giorni) =
esclusa e contata, visibile solo con `--include-expired` e marcata.
Risultati con excerpt redatto (segreto-like ed email), matched_terms,
score BM25+recency spiegato, `auto_open/auto_resume/auto_apply=false`.

## Gate domani — NON implementato in questa fase

- **Cache-maximal**: registrato come gate 2026-12-30. Rivalutare con
  crediti disponibili (misura reale hit-rate/costo su prefissi veri,
  confronto col prefix-audit di questa fase); eventuale ricreazione
  nativa solo dopo quel gate e decisione operator. Nessun codice ora.
- **KVHawk / superfact AST**: registrato come gate 2026-12-30.
  Rivalutare con crediti: licenza, RAM su local-host, valore oltre
  codebase-memory/AST stdlib, dati ammessi (mai INTERNAL/SECRET verso
  componenti esterni). Eventuale ricreazione nativa solo dopo gate.
  Nessun codice, download o installazione ora.

## Test negativi

`tests/test_fase259_native_shadow.py`: ciclo/self-loop/duplicato/chain
manomessa causali; failure-fix proposed/failed/skipped/senza evidenza/
stale/segreto; settlement SECRET/segreto-like/stale/over-budget senza
contenuto nel receipt; prefisso volatile/ordering/non-canonico;
ladder gap/stale/skipped/failed; sessioni scadute/SECRET/redazione/
file read-only; auto-apply/promote/default rifiutati ovunque;
catalogo/componenti/config coerenti (catalogo 128, componenti 109).

## Promozione

Come ogni shadow: solo con outcome reali misurati per pattern (edge
usati in diagnosi, failure-fix ritrovati e applicati con esito,
settlement che intercetta drift, prefissi stabilizzati con riuso
misurato, need-search che trova la sessione giusta), zero critici e
gate operator. Fino ad allora: shadow, nessun default, core-lite
invariato.
