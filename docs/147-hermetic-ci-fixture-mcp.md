# 147 — Hermetic CI: fixture MCP sanitizzate (2026-12-25)

CI run ea71ad1 rossa 3 failed/94 passed su Python3.11/3.13, tutti
dipendenze locali non hermetic, non regressioni runtime:

1. Fase119 health hook: ROOT default ~/.deepseek inesistente sul
   runner, probe spawn_error. Fix: risoluzione root hook
   FANGBRIDGE_ROOT > checkout contenente hooks/ > ~/.deepseek;
   deployment personale invariato (hook in ~/.deepseek/hooks).
2. Fase126 E2E cohesion: mcp-catalog.json (e profili/mcp.json)
   locali gitignored assenti in checkout pulito. Fix: fixture
   committate config/examples/ con soli nomi server e _status
   catalogo, nessun command/args/env/url/segreto; locale reale
   ha precedenza, sorgente local|example dichiarata in cohesion.
3. Fase136 self-model: runtime_mcp_core_lite [] senza mcp.json
   locale. Fix: runtime_mcp_servers() con fallback esempio e
   runtime_mcp_source nel self-model.

Nessuno skip debole: i 3 test esercitano la stessa superficie in
CI; test147 verifica risoluzione root/env, precedenza locale su
esempio, sanitizzazione fixture e sincronia nomi/stati coi locali
quando presenti. Conteggio76/62 invariato, shadow non promossi,
pinning esclusa. Rollback revert commit147.

Verifiche 2026-12-25: test119+126+136+147+76 23 passed locale;
simulazione checkout pulito (soli file tracciati/non-ignorati, HOME
temporanea, FANGBRIDGE_ROOT assente, mcp.json/mcp-catalog.json locali
assenti) subset CI completo 103 passed; cohesion pulita findings[]
mcp_sources example/example/example catalogo120, discover76
findings[], E2E8/8 PASS; mypy src Success114 file, hook strict OK.
CI remota Python3.11/3.13 da verificare dopo push gate operator.

CI run 51840748787 (5fe1155): step hermetic PASS su Python3.13
(test119/126/136/147 verdi, cohesion/discover/leak verdi, wheel e
ruff verdi); job rossi per cause preesistenti distinte: 3.11 install
dev lock impossibile (numpy2.5.5 richiede Python>=3.12) e coverage
subset collection test_import_memory path ~/.deepseek hardcoded.
Fix successivo: matrice CI 3.12/3.13 dichiarata, path
test_import_memory da checkout. Coverage subset resta da riverificare
in CI con dipendenze dev installate.
