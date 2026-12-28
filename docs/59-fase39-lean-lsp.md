# Fase 39 — Lean LSP MCP minimo, profilo matematica

Data: 22 dicembre 2026, notte. Base: roadmap report 51, Fase 39
("Lean LSP MCP minimo profilo matematica; gate: lemma utile, assiomi
verificati, RAM accettabile"), scheda `lean-lsp` in
`docs/esperimenti/README.md`. Repo `~/.deepseek` su local-host, master
`90199f4` (Fase 38), working tree pulito all'avvio, 9 commit avanti
su origin, nessuna sessione CodeWhale attiva (solo server MCP analyst
residenti), RAM 3.420 MB totali, ~1.278 MB disponibili, swap
1.623/1.709 MB (95%): sequenza singola. **Nessun push** (push solo a
fine Fase 45, repo privato da riverificare). Esito: **toolchain Lean
assente e non installata (blocco con evidenza); server MCP minimo
implementato read-only-first con degradazione onesta
`backend_unavailable`, progetto pinnato senza Mathlib, build/run/
search con gate chiusi, trigger `potential`, protocollo LSP
verificato via mock.** Il gate di promozione (lemma utile, assiomi
verificati, RAM) resta aperto finche' il backend non esiste.

## 1. Analisi preliminare (evidenza, prima di toccare codice)

### Toolchain: assente, installazione pesante

- **Dimostrato su local-host**: nessun `lean`/`lake`/`elan` in PATH,
  nessun `~/.elan`, nessun pacchetto dpkg lean/elan, nessun file
  `.lean`/`lean-toolchain`/`lakefile*` in home. CPU N4200 x86_64
  senza AVX, glibc 2.43 (compatibile in teoria), disco libero 43 GB
  (il disco non e' il vincolo; lo sono download e RAM).
- **Dimostrato da release ufficiali** (ricerca 2026-12-22): asset
  linux della release v4.30.0 ~496 MB (altre piattaforme 494–788 MB);
  v4.24.0 ~424–438 MB; tarball v4.33/4.34 ~544–554 MB; elan ~5 MB.
  Toolchain scompattata storicamente ~0,7–0,9 GB, fonti recenti
  indicano fino a ~3 GB per versione installata. Mathlib esclusa a
  priori dal vincolo di fase (progetto Mathlib ~7,5 GB secondo fonte
  universitaria; cache/build fuori scala su N4200).
- Confronto con precedenti di progetto: Promptfoo 36,5 MB rinviato
  (Fase 34), catena Serena >=36,8 MB rinviata (Fase 38). Lean e'
  **un ordine di grandezza sopra** (~0,5 GB solo download), con in
  piu' processo LSP/elaborazione su RAM 3,4 GB e swap al 95%: RAM a
  runtime **non misurata** (ipotesi: centinaia di MB per file
  banali senza Mathlib; da misurare solo in finestra dedicata).
- Conclusione: installare ora violerebbe "niente download pesanti"
  e i precedenti Fasi 34/38. Blocco registrato in REGISTRO-SCARTI;
  si completa tutto cio' che non richiede il backend.

### Superfici esistenti riusate

- Profilo `matematica` opt-in (Fase 32): sympy ristretto + z3 +
  epistemic, env vuota, trigger A promoted (Kaprekar 0,90,
  simbolico/Z3 0,85; il pattern simbolico cattura gia'
  `teorema|dimostra`, quindi il trigger Lean deve precederlo).
  Profilo e catalogo sono config runtime **gitignored**: aggiornati
  su disco su local-host, non nel commit (come Fase 32).
- `fang_mcp_common.serve` (Fase 36) per il server; gate L1 con
  pattern read/ask per nome tool; scheda `lean-lsp` gia' presente
  con sicurezza "progetto minimo pinnato, read-only prima,
  build/run/search con gate, ricerche remote query minimizzate" e
  promozione "lemma utile, niente sorryAx, RAM/tempo accettabili".

## 2. Implementazione

- `mcp-servers/fangbridge_lean.py` (stdlib-only, 7 tool):
  - `lean_status` read-only: binario, toolchain pinnata, gate.
  - `lean_diagnostics`/`lean_goals`/`lean_hover` read-only: sessione
    LSP effimera per chiamata (`lean --server`, initialize, didOpen,
    `publishDiagnostics`/`$/lean/plainGoal`/`textDocument/hover`,
    shutdown+kill a timeout 20 s). Solo file `.lean` dentro il
    progetto pinnato (traversal respinto), contenuto opzionale in
    memoria mai scritto, cap 64 KB input/12 KB output, env
    subprocess ripulita (PATH/HOME), niente shell/segreti/rete.
    Onesta' epistemica: elaborare un file Lean esegue tattiche ed
    eventuali `#eval`; "read-only" = nessuna scrittura nostra, non
    assenza di calcolo. Diagnostiche pulite senza warning `sorry`
    danno `kernel_checked_no_errors_no_sorry`; altrimenti stato
    dichiarato non verificato. Senza binario: `backend_unavailable`
    con `epistemic_status=unverified_backend_absent`, mai successo
    finto.
  - `lean_build`/`lean_run`/`lean_search`: **gate chiusi di
    default**, apertura solo con `FANG_LEAN_ALLOW_BUILD/RUN/SEARCH=1`
    nel profilo (decisione operator) e gate L1 `ask` (pattern
    `lean_(build|run|search)`; i read-only sono allow espliciti
    `lean_(status|diagnostics|goals|hover)`). Build/run eseguono
    codice Lean del progetto: mai di default. Search solo testuale
    locale nel progetto (max 50 hit), ricerca remota **non
    implementata**: nessuna query esce dalla macchina.
- `lean-minimal/`: progetto pinnato `leanprover/lean4:v4.30.0`
  (versione con asset ufficiale verificato in ricerca), lakefile
  senza dipendenze e senza Mathlib, `LeanMinimal/Basic.lean` con
  definizione `kaprekarStep`, lemma `kaprekarStep 6174 = 6174` per
  `decide` e `add_zero_example`, `#print axioms` commentato per la
  verifica `sorryAx` a backend presente. Baseline dichiarata, **non
  verifica eseguita**. `.lake/` gitignored.
- Profilo matematica: aggiunto `fangbridge-lean` `_status=
  experimental`, env vuota (4 server); catalogo: entry disabled
  (116 server). Trigger meta-router matematica A **`potential`**
  0,80 (`lean4|prova formale|verifica formale|assiomi|sorryax|
  lakefile|mathlib` → lean_status → lean_diagnostics → epistemic),
  prima del trigger simbolico; promoted solo a backend+lemma
  verificati. Test Fase 32 aggiornati per il nuovo server/trigger
  potential (asserzioni esatte documentate).
- Documents reali: scheda `lean-lsp` con esito, REGISTRO-SCARTI
  Fase 39, COESIONE, MATRICE-COERENZA (riga experimental),
  TRIGGER-META-ROUTER, TEST_REGISTRY, questo report in `docs/`.
  Backup pre-modifica: `~/backups-fangbridge/fase39-20261222/`.
  Rollback: `git revert` del commit + rimozione entry da
  profilo/catalogo runtime; progetto resta file ordinario.

## 3. Verifica

- `tests/test_fase39_lean.py` (7 test, venv fangbridge, senza Lean):
  status assente onesto; protocollo LSP contro mock stdlib
  (diagnostics pulite/`sorry`, goals, hover); gate chiusi e search
  locale aperta da env; traversal/limiti/posizione; coerenza
  profilo/catalogo/trigger/gate (skip in CI pulita come Fase 32);
  progetto pinnato no-Mathlib e blocco documentato; contratto MCP
  stdio (initialize/tools/list 7 tool/lean_status). Aggiunto al
  subset CI.
- Contratto profilo matematica su local-host: 4/4 (sympy, z3, epistemic,
  lean). Regressioni mirate Fase 32/34/38 e subset CI: vedi
  TEST_REGISTRY Fase 39 per i numeri finali.
- Nessun demone nuovo, nessuna config CodeWhale core toccata,
  nessun download, nessuna rete dal server.

## 4. Blocchi, residui, riattivazione

- **Blocco**: toolchain assente; download ufficiale ~0,5 GB +
  scompattato ~0,7–3 GB + RAM LSP non misurata su 3,4 GB/swap 95%.
  Gate Fase 39 chiuso come "server pronto + blocco registrato",
  **non** come promozione: lemma e assiomi non verificati.
- Riattivazione (decisione operator, finestra dedicata o macchina
  esterna): installare elan + toolchain pinnata v4.30.0 (mai
  Mathlib senza nuova decisione), misurare RAM/tempo LSP su
  `lean-minimal`, `lean_diagnostics` zero errori/zero `sorry`,
  `#print axioms` senza `sorryAx` via gate run temporaneo, lemma
  utile reale (es. passo Kaprekar o invariante) confrontato con
  baseline SymPy/Z3; solo allora trigger promoted e `_status`
  active. Se RAM/tempo non accettabili: scarto definitivo.
- Residui: sessione LSP per chiamata (niente demone: costo avvio da
  misurare a backend presente); search remota assente per design;
  checkpoint Task Observer di fase da registrare lato orchestratore
  (subagenti solo report).
- Commit locale con scan segreti, nessun push (fine Fase 45).
