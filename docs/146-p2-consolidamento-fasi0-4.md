# 146 — P2 consolidamento ridotto fasi0-4 (2026-12-25)

Baseline d63e5ca origin aligned, dirty solo pinning esclusa, CI rossa
path hardcoded Fase118. Implementato sequenziale:

0. Baseline snapshot d63e5ca, inventario live21/opt-in29/shadow11/
   blocked11/excluded4 invariato, API preservate.
1. CI/hermetic: test118 path relativo repo, CI matrice Python
   3.11/3.13 subset, test146 in CI.
2. Intent catalog canonico `fangbridge.intent_catalog` in wheel;
   shim `mcp-servers/intent_catalog.py` per hook/meta-router repo-local,
   stessa route/version, nessuna tassonomia duplicata. Wheel smoke
   install fuori root: classify_route + IntentRouter.
3. Path configurabili: `fangbridge.paths.fangbridge_root()`
   precedenza FANGBRIDGE_ROOT > checkout > ~/.deepseek personale;
   health hook stessa env, default personale invariato.
4. Security/lifecycle mirati: dispatch gate characterization
   test118 invariato, MemoryStore close/context idempotente ownership
   esplicita. Nessun layer/DI generale, licenza/release/mutation,
   promozione shadow, DB merge, registrazione/spesa.

Doppio modo dichiarato: package core installabile CI/team + deployment
personale ~/.deepseek integrato CodeWhale. Rollback revert commit146.
Push solo recap+conferma operator, pinning esclusa.

Verifiche 2026-12-25: test146+118+120+121+76+82 24 passed;
subset CI locale blocchi 44+19+34=97 passed; cohesion findings[],
discover76 findings[], E2E8/8, mypy src Success114 file, wheel
install fuori root classify_route/IntentRouter OK catalog_version
invariata sha256:fec7208681db9282, leak changed18 hits0, diff-check OK.
CI remota 3.11/3.13 da verificare dopo push gate operator.
