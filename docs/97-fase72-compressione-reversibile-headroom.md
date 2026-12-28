# 97 — Fase72 compressione reversibile interna + headroom bloccato

Data: 2026-12-24. Sequenza Fasi71-76 autorizzata operator, Muse diretto,
nessun push/live/default, pinning esclusa per sempre.

## Implementato (interno, offline/shadow)

`src/fangbridge/context_compression.py` stdlib: vista compressa
deterministica di output tool (dedup righe, head 20, finestra intorno a
righe critiche FATAL/ERROR/Traceback/CRITICAL, redazione Fase71 nella
vista) + handle SHA-256 completo e cache **solo in memoria** LRU
(64 voci / 8 MiB default) per retrieval byte-exact dell'originale.
Nessuna persistenza su disco di originali INTERNAL/SECRET; oltre cap la
vista resta prodotta ma il retrieval non e' garantito (dichiarato,
KeyError tipizzato su eviction). Token stimati chars/4, dichiarati come
stima, non tokenizer. CLI eval: `scripts/fang-context-compression`.

Eval sintetico (json_array/log_dump/code_dump/prose): exactness e
risparmio misurati su local-host, vedi Verifica. Contratto per qualsiasi
candidato esterno: retrieve(handle)==originale byte-exact, riga critica
presente in vista, canary assente dalla vista.

## headroom esterno: BLOCKED_NOT_ENABLED

Audit fonti primarie staging 2026-12-24: headroomlabs-ai/headroom
Apache-2.0, commit `43cfe556b3717d78876c742ef6a031c52b29ff55`, release
v0.46.0, PyPI `headroom-ai==0.46.0` (import `headroom`; PyPI `headroom`
e' altro progetto), wheel ~16 MB. Beacon anonimo ON di default, update
check e download runtime (Kompress HF, ONNX CDN) possibili: env offline
obbligatoria `HEADROOM_OFFLINE=1 HEADROOM_BEACON=off
HEADROOM_TELEMETRY=off DO_NOT_TRACK=1 HEADROOM_UPDATE_CHECK=off
HF_HUB_OFFLINE=1`. Extras [ml]/[all] vietati su local-host 3,3 GB senza misura.
Proxy/wrap esclusi sempre (traffico provider + possibili token OAuth).
Hash wheel non registrato, tool assente su local-host (verificato): **nessun
download autorizzato**.

`HeadroomAdapter` resta `BLOCKED_NOT_ENABLED` senza
`FANGBRIDGE_EVAL_ALLOW_EXTERNAL=1` **e**
`FANGBRIDGE_HEADROOM_PINNED_SHA256` registrato da operator; anche allora
solo libreria `compress()` in-process con env offline forzata prima
dell'import. Eval reale futura in venv isolato: exactness/FATAL/canary
sullo stesso harness, RSS import/compress su hardware classe local-host,
schema MCP 3 tool se mai proposto; wiring solo gate operator.

## Verifica

local-host 2026-12-24: unittest Fase72+Fase71 10 passed; exact_retrieval 4/4,
FATAL preservato json/log, risparmio stimato chars/4: json 97.2%, log 92.3%,
prose 91.6%, code 85.2%; headroom BLOCKED_NOT_ENABLED (assente su local-host).
Secret scan diff: 0 segreti reali (solo canary sintetico nei test).
Rollback: revert commit Fase72; cache volatile, nessun dato persistente.

## Gate operator aperti

Download wheel pinnata `headroom-ai==0.46.0` (o successiva pinnata) +
SHA-256 per eval reale; eventuale uso della compressione interna nel
percorso live (mai default senza misura su output reali redatti).
