# Fase 47 — pulseengine Rust prototipo fuori repo (D1)

Data: 22 dicembre 2026, notte. Base: roadmap report 51 §2.7 e
ADR 0006 (D1 approvata da operator: prototipo Rust fuori dal repo
principale, 3-4 tool read-only, benchmark avvio/RAM contro baseline
Python, soglia dichiarata prima; migrazione Rust del progetto: non
fare, ADR 0009). Base git: Fase 46 commit locale `b4f87a6`, working
tree pulito all'avvio, nessuna sessione CodeWhale/Chrome attiva,
RAM disponibile ~1.832-1.862 MB, swap libero, load ~0,9.
Sequenza singola, `nice -n 10`, `cargo build -j1`.
**Nessun push in questa fase** (commit locale registri, scan segreti).

## 1. Analisi preliminare (evidenza)

- Toolchain presente su local-host: rustc/cargo 1.95.0, Python 3.14.4.
  Nessun collo CPU-bound dimostrato in Python (colli reali: rete,
  contesto LLM, RAM modelli): il prototipo misura avvio/RAM di un
  server MCP stdio, non promette una migrazione.
- Prototipo fuori repo in `~/workspace/pulseengine-prototype`
  (utente): `src/main.rs` (solo serde_json), `baseline_python.py`
  sullo stack reale `fang_mcp_common.serve`, `bench.py`, README.
  Il repo `~/.deepseek` riceve solo report/registri/test/numeri.
- Cache crate locale inutilizzabile offline: `serde 1.0.229`
  presente ma **yanked**, risoluzione `--offline` fallita con
  evidenza. Build online da crates.io (serde_json 1.0.157,
  serde 1.0.230): download piccolo, registrato come caveat
  riproducibilità offline.

## 2. Metodo (gate dichiarato prima)

4 tool read-only a semantica identica Rust/Python:
`pulse_status`, `sys_snapshot` (/proc meminfo/loadavg/uptime),
`file_stat` (metadata sotto HOME, nessun contenuto, path fuori
HOME rifiutato), `text_stats` (chars/words/lines + FNV-1a64).

Gate (ADR 0006, prima della misura): **avvio mediano Rust < 50 ms
E RSS mediano Rust < 15 MB**, con parità funzionale sui 4 tool.
Avvio = spawn -> risposta `initialize`; RSS = VmRSS dopo
`tools/list` + 4 chiamate (picco VmHWM coincidente). 30 run per
runtime alternati Rust/Python, 3 warmup scartati, sequenza singola.

Build: `cargo build --release -j1` 25,18 s wall, picco RSS
264.704 KB (~258 MB), binario stripped 499 KB. Build leggera per
local-host in finestra libera; non gratuita in RAM critica.

## 3. Risultati (misurati)

| Runtime | Avvio mediano | Avvio p95 | list+4 call mediano | RSS mediano |
|---|---|---|---|---|
| Rust pulseengine | **3,213 ms** | 4,007 ms | 1,663 ms | **2,416 MB** |
| Python fang_mcp_common | 85,967 ms | 95,006 ms | 3,484 ms | 12,730 MB |

Parità 5/5: tools/list identica, `pulse_status` uguale salvo campo
`runtime`, `text_stats` e `file_stat` byte-identici, chiavi
`sys_snapshot` uguali. Errori verificati entrambi: parse error
-32700, method not found -32601, `file_stat` fuori HOME rifiutato.
Divergenza nota: tool sconosciuto -> Rust result `isError`,
Python `fang_mcp_common` errore JSON-RPC -32602 (da allineare in
eventuale promozione).

**Gate superato con margine ampio**: avvio 3,2 ms << 50 ms
(26,8x più veloce del baseline), RSS 2,4 MB << 15 MB (5,3x meno).
Lettura onesta: anche il baseline Python sta sotto 15 MB RSS;
il risparmio assoluto per server è ~83 ms di avvio e ~10,3 MB RSS
con tool banali. Server reali importano di più: il delta Python
crescerebbe, ma non è misurato qui (derivato, non dimostrato).
Su un profilo da 7 server il risparmio RSS stimato sarebbe
~70 MB: rilevante su 3,4 GB solo se quei server restano residenti,
cosa che i profili opt-in già limitano.

## 4. Verdetto

Gate passato (ADR 0016): pulseengine è un **candidato dimostrato**
per eventuali server MCP read-only leggeri, ma **nessuna wiring in
questa fase**: prototipo resta fuori repo, nessun profilo/catalogo/
trigger, nessuna migrazione Rust. La promozione (porting di un
tool reale, allineamento errori -32602, costo secondo toolchain e
build 25 s/258 MB, manutenzione doppia) è decisione di operator in
Fase 48 (revisione registro scarti), con i numeri qui sopra.
Rollback: cancellare `~/workspace/pulseengine-prototype` su local-host;
nel repo revert del commit registri. Nessun demone/config toccato.

## 5. Artefatti e verifica

- Fuori repo (local-host): `~/workspace/pulseengine-prototype/`
  (Cargo.toml/lock, src/main.rs, baseline_python.py, bench.py,
  README, results.json, build.log, target/release/pulseengine).
- Nel repo: questo report, ADR 0016, `evals/pulseengine_results.json`
  (gate+metodo+numeri registrati), `tests/test_fase47_pulseengine.py`
  (5 test senza cargo: gate dichiarato, numeri registrati sopra
  soglia con margine, baseline reale più lento/pesante, gate fallisce
  se numeri peggiori/parità rotta, nessuna wiring catalogo/profili),
  registri COESIONE/MATRICE/DECISIONS/REGISTRO-SCARTI/ROADMAP/
  TEST_REGISTRY/esperimenti/adr/evals + subset CI.
