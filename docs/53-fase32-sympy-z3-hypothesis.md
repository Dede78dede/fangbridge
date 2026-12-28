# Fase 32 — SymPy proprio ristretto + Z3 + Hypothesis (profilo matematica)

Data: 21 dicembre 2026, sera. Base: roadmap report 51 (Fase 32), report 48
§4, prototipo `fangbridge-sympy-prototype` (11 test), Fase 33 memoria già
committata (`fcc3a2c`). Repo `~/.deepseek` su local-host, master, working tree
pulito all'avvio, sessione operator su core (7 server) non toccata: nessun
`apply` di profilo, sequenza singola (RAM disponibile ~1,15 GB).
**Nessun push** (push solo a fine Fase 45 per istruzione operator).

## 1. Analisi preliminare (evidenza, prima di toccare codice)

- Esisteva già `mcp-servers/fangbridge_sympy.py` **attivo nel profilo
  coding**, ma usava `sympify(expr)` su input libero del modello, senza
  timeout, limiti o stato epistemico. Verificato su local-host che `sympify`
  esegue codice arbitrario (`__import__(...).getcwd()` ha restituito la
  cwd): è esattamente il rischio che il report 48 vietava. Fase 32 quindi
  non duplica un server: **sostituisce** quell'implementazione con quella
  ristretta, conservando nome server e nomi tool storici, e la sposta nel
  nuovo profilo opt-in `matematica`.
- Interpreteri reali su local-host (nessun download necessario):
  - `python3` di sistema: SymPy 1.14.0 in user site-packages
    (import 1,1 s, RSS 51 MB), niente Z3/Hypothesis/pytest;
  - `~/kaprekar1/.venv`: SymPy 1.14.0 + **z3-solver 5.3.2.0 già
    installato** (import+check 0,42 s, RSS 59 MB);
  - `~/venvs/fangbridge`: pytest 9.2.0 + **Hypothesis 6.177.1 già
    pinnata** in `requirements-dev.txt`, niente SymPy/Z3.
  Decisione: SymPy sul python3 di sistema (come tutti i profili), Z3 sul
  venv kaprekar1 esistente, Hypothesis nel venv fangbridge. Zero pacchetti
  scaricati; versioni pinnate in `requirements-dev.txt` con nota
  interprete. Accoppiamento residuo dichiarato: se `~/kaprekar1/.venv`
  sparisce, `fangbridge-z3` risponde `backend_unavailable` tipizzato.
- Kaprekar classify larghezza 5 con orbita per start: >10 s misurati su
  local-host (20 passi × 100k start = 10,06 s). Serve memoizzazione sul grafo
  funzionale: ogni stato risolto una volta (attrattore + distanza).
- Profili/catalogo sono config runtime gitignored (600): `coding` 25,
  catalogo 114 (active 75). Gate L1: i nomi tool matematici non
  matchavano né read né ask (allow implicito, non dichiarato).
  Meta-router: nessun trigger matematico. Contract runner: crashava con
  traceback su binario fuori PATH invece di riportare FAIL.

## 2. Implementazione

- **`mcp-servers/fang_math_parser.py`** (nuovo, stdlib-only): parser AST
  in allowlist condiviso SymPy/Z3. Simboli `x y z n t k`, costanti
  `pi E phi I`, funzioni `sqrt Abs sin cos exp log factorial`, operatori
  `+ - * / ** %`; vincoli con una sola comparazione. Limiti: 500
  caratteri, 200 nodi, profondità 32, costanti ≤1e12, esponente numerico
  ≤64, risultato numerico stimato ≤1000 cifre (blocca `(10**12)**64`),
  fattoriale ≤1000, niente costanti non finite. Mai `sympify`/
  `parse_expr`/`eval`.
- **`mcp-servers/fangbridge_sympy.py`** (riscritto, v2.0.0, 8 tool):
  `kaprekar_step/orbit/classify` in aritmetica esatta pura (classify
  memoizzato, larghezza ≤5), `sympy_simplify/factor/expand/solve/verify`
  con dominio opzionale `generic|real|positive|integer`. SymPy lazy
  (tools/list in 0,1 s senza import), timeout SIGALRM 5 s (classify
  15 s), `RLIMIT_AS` 512 MB in `main()`, output ≤10000 caratteri, ogni
  risultato con `epistemic_status`, dominio e `elapsed_ms`;
  `not_proven` ≠ falso, con rimando a Z3/Lean. Backend assente =
  errore tipizzato, tool Kaprekar sempre attivi.
- **`mcp-servers/fangbridge_z3.py`** (nuovo, 2 tool):
  `z3_counterexample` (lhs≠rhs, vincoli opzionali) e
  `z3_solve_constraints`. Domini `int|real`, bound di default [-10,10]
  dichiarati nel risultato, solver timeout 5 s, esponente intero
  costante 0..16, solo `Abs` (+`sqrt` su reali); costanti trascendenti
  rifiutate (non rappresentabili esattamente). Stato epistemico preciso:
  `demonstrated_counterexample`, `demonstrated_within_bounds` (unsat
  bounded ≠ prova generale), `demonstrated_by_smt_unsat` (solo
  unbounded), `unresolved` (unknown).
- **Profilo `matematica`** (nuovo, opt-in, env vuota = zero segreti):
  `fangbridge-sympy` (python3), `fangbridge-z3`
  (`~/kaprekar1/.venv/bin/python`), `fangbridge-epistemic` (anche in
  coding). SymPy **rimosso da coding** (25→24): import pesante solo su
  richiesta. Catalogo: 114→115 voci, active 75→76, sympy/z3 in
  matematica con `_contract_test`/`_real_tool_test` Fase 32. Backup
  preventivo in `~/backups-fangbridge/fase32-20261221-234847/` (600).
- **Trigger meta-router**: due voci promosse categoria A, profilo
  matematica — Kaprekar/attrattore/6174 (0,90 →
  kaprekar_orbit→kaprekar_classify→epistemic_check) e
  simbolico/identità/equazione/controesempio/Z3 (0,85 →
  sympy_verify→z3_counterexample→epistemic_check).
- **Gate L1**: allowlist read esplicita per i tool matematici
  (`kaprekar|sympy|symbolic|z3_|epistemic|verify`); nessun tool
  distruttivo presente, deny/ask invariati.
- **`scripts/fang-mcp-contract-test`**: binario assente = FAIL tipizzato,
  non crash del runner.
- Docs/registro: COESIONE, MATRICE-COERENZA (conteggi, appendice, sezione
  Fase 32), TRIGGER-META-ROUTER, TEST_REGISTRY, ROADMAP-INTEGRAZIONI
  (riga 32 chiusa), scheda esperimento `sympy-z3-hypothesis` aggiornata,
  REGISTRO-SCARTI (implementazione `sympify` libero scartata).

## 3. Verifica (local-host, sequenza singola)

- `tests/test_fase32_math.py` (19 test: casi noti, negativi parser,
  invarianti Hypothesis, config/gate/trigger) nei tre interpreteri:
  venv fangbridge pytest **15 passed, 4 skipped** (simbolico/Z3 assenti
  lì; le 4 proprietà Hypothesis girano: orbita width4 → 6174/0000,
  passo multiplo di 9, parser su polinomi generati, garbage → solo
  `Rejected`); python3 sistema unittest **15 OK, 2 skipped** (Z3);
  kaprekar1 venv unittest **15 OK, 0 skipped** (SymPy+Z3+config).
  Classify memoizzato confrontato con oracolo brute-force indipendente
  (width 4: bacini e max passi identici).
- Casi noti: 6174 bacino 9990/10000 max 7 passi; 495 bacino 990/1000;
  width 5 esaustivo in **1,45 s** su local-host (cicli 61974…/62964…/53955…,
  bacini 48480/48320/3190/10); `sqrt(x**2)=x` not_proven generico,
  provata con `domain=positive`; solve `x**2=4` → ±2.
- Catena reale MCP stdio: `sympy_verify sqrt(x**2)=x` → `not_proven`
  (1,61 s incluso import) → `z3_counterexample` → **controesempio
  x=-9** (0,23 s); `x*x==2, x>0` reali → modello 1.4142135623?;
  input `__import__` rifiutato tipizzato. RSS server ~55-56 MB.
- Meta-router reale `fang_propose`: entrambe le frasi di prova →
  profilo matematica, categoria A, confidenza 0,95, nessuna
  approvazione richiesta, sequenza attesa, `fang-mcp-profile apply
  matematica`. Gate: tool matematico allow (stdout vuoto), tool `wipe`
  deny (invariato).
- Contratto profili completo: **96/96 PASS** (core 7, coding 24,
  memoria 7, web 8, proattivo 12, nicchia 14, telefono 2,
  privilegiato 19, matematica 3, sperimentale 0). Fast suite CI
  **83 passed, 3 skipped** (baseline invariata). Ruff pulito sui file
  nuovi/modificati Fase 32 (rilievi gate preesistenti invariati).

## 4. Blocchi, residui, rollback

- Nessun blocco: Z3 e Hypothesis erano già presenti; nessuna
  installazione pesante, nessun download.
- Residui dichiarati: (a) Z3 dipende da `~/kaprekar1/.venv` (venv di un
  altro progetto operator): se va consolidato, creare venv dedicato o
  installare `z3-solver==5.3.2.0` in user site — decisione operator,
  finché non serve il fallback è tipizzato; (b) catalogo `_profile`
  memoria conta 8 contro 7 nel profilo (preesistente, non Fase 32);
  (c) `sympy_solve` completezza non certificata per casi
  trascendenti/parametrici (dichiarata nel risultato); (d) promozione
  definitiva dopo uso reale: metriche chiamate/timeout/rifiuti da
  osservare in sessione (scheda esperimento).
- Rollback: `fang-mcp-profile apply core` (o profilo precedente) +
  rimozione `mcp-profiles/matematica.json`; codice: revert del commit
  Fase 32; config: backup `~/backups-fangbridge/fase32-20261221-234847/`.
  Nessun dato persistente creato dai due server.
- Commit locale con scan segreti, nessun push (fine Fase 45).
