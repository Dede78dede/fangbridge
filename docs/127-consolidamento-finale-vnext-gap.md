# 127 — Consolidamento finale vNext R0-R8 e gap Fasi91-96

Data 2026-12-25. HEAD verificato 377a764, 9 commit locali ahead
origin b6b5880, pinning docs/deepseek-pinning-monitor.md unica modifica
residua esclusa per sempre. Nessun push senza operator e riverifica repo
PRIVATE immediata.

## Analisi risultati vNext

R0/R1 policy/cache/dispatch fail-closed, R2 process/MCP/registry bounded,
R3 intent unico, R4 memory/storage owner separati, R3/R4 residual
orchestrator/concurrency/cancellation/recursive budget e DB 600, R5
gateway free-first quota/retry/circuit/OpenAI-SSE, R6 hook/observability
bounded, R7 packaging/CI/mypy ratchet, R8 E2E/soak/restore offline.
Il pacchetto team parallelo era utile ma baseline obsoleta: integrati solo
finding dimostrati su HEAD reale, resto mappato roadmap117 senza duplicazioni.

## Test finali rieseguiti 2026-12-25

- pytest vNext 118-126: 38 passed (Python3.14 + site-packages 3.13).
- free-pool/router subset: 29 passed, 1 skipped.
- MCP contract: PASS 61/61.
- cohesion: ok findings [], 58 componenti prima doc127, core-lite 3.
- discover audit: 67 voci prima doc127, findings [].
- E2E offline: 8/8 PASS cohesion/discover/budget-quota/memory-gate/
  gateway/hook/restore/soak sintetico.
- leak scan changed origin..HEAD: scanned70 hits0.
- git diff --check origin..HEAD: ok; diff 71 file +4293/-1299.
- mypy locale NON rieseguito con successo: shim ~/.local/bin/mypy e
  pacchetti python3.13 incompatibili runtime python3.14
  (ModuleNotFoundError librt.internal). Resta evidenza R7 mypy Success
  106 file/ratchet 4 legacy, da riverificare CI/ambiente coerente Fase96.
- ResourceWarning test R2 file non chiusi: non bloccante, fix igiene test
  Fase96, nessun impatto runtime dimostrato.

## Prova CodeWhale consolidamento

operator ha revocato divieto per prova. Wrapper budget explore/internal
DeepSeek Flash low off-peak 2026-12-25 15:21 CET, plan cap18000
cache-miss, max3 turni/4 tool, permission plan. Esito PASS identita/stato:
CodeWhale personale operator sola lettura, MCP core Engram2/codebase-memory14/
contract3, vNext live/opt-in e shadow/blocked distinti, discover max3 e
budget dichiarati, limiti runtime non verificati. Usage input30082,
cache-hit19328, cache-miss10754, output833, reasoning430, latenza10.5s,
costo stimato circa0.0022 USD tariffe Flash off-peak receipt. Nessun file
modificato, segreti/.env non letti; warning .env symlink loop secure-open.
Limite: evidenza statica component-state/HEAD, budget residuo riportato
confuso (18k nonostante uso), modello/provider non auto-visibile in modo
affidabile. Non prova utilizzo integrale reale ne promozione shadow.

## Gap verso completamento roadmap117

Fase91 provider free: Inferway/Malibu/freelm blocked registrazione operator
no-carta/pin-hash/eval PUBLIC; gateway legacy modelli divergenti da
free-pool, aggiornare solo eval live. OneAI/Janus/Prometheus/OpenCode
osserva, APInex/MForege excluded.
Fase92 eval/cascade/context: mancano outcome reali/A-B, token miss/task
-20% pari qualita, cascade/context shadow non promossi, cap stop a usage
osservato puo superare residuo.
Fase93 discovery/skill/memory/meta-router: skill trigger metadata povera,
cache trust/policy/registry version, meta-router/capability/skill/transcript
shadow, DB merge/purge/ingestione/vector e directory775/umask gate operator.
Fase94 standalone/launcher/dashboard/sandbox/quota: frontend integrato
verificato operator, dashboard read-only opt-in, TUI budget soft, profili
libero/controllato/osservazione da provare uso reale, hook legacy observer.
Fase95 retrieval/voice/code: embed shadow PUBLIC, FTS5 default INTERNAL,
Kokoro/DiffCI/Serena/jscpd/markitdown blocked pin/hash/RAM/eval, Playwright
opt-in pesante, DBHub snapshot opt-in.
Fase96 qualita/sicurezza/backup/maintenance: lock/SBOM/CI SHA pin, secret
storici nomi-only rotazione gate, mypy ratchet/ambiente coerente, orchestrator
legacy contract, soak/restore reali, manutenzione daily free T0+3/+7/+14,
rete/power solo configurazione esistente/backup/operator presente.

## Gate residui e ordine

1. Push vNext+consolidamento solo operator, PRIVATE immediata, pinning esclusa.
2. Fase91 registrazioni gratuite operator, shadow PUBLIC eval.
3. Fase92 outcome reali prima promozioni shadow/live.
4. Dati personali merge/purge/ingestione/vector solo backup hash/rollback/
   evidence/gate esplicito.
5. Installazioni esterne solo pin/hash/licenza/sandbox/RAM/schema/eval.
6. Spesa/paid fallback/peak override solo operator.

Rollback: revert commit consolidamento; vNext revert per blocco R8..R0.
