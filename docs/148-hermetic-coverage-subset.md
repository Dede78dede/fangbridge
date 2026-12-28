# 148 — Hermetic coverage subset CI (2026-12-25)

CI run 51841177066: step hermetic Fase147 verde Python3.12/3.13,
coverage subset rosso 18 failed/261 passed. Cause verificate in
checkout pulito (git archive, HOME temporanea), nessuna indebolita:

1. `tests/test_router.py`, `test_import_router.py`, `test_memory.py`,
   `test_defense_policy.py`: base subprocess/src hardcoded
   `~/.deepseek`, assente sul runner. Fix: root da `__file__`,
   `sys.executable`, HOME temporanea condivisa per il server memory
   (mai DB reale nei test).
2. `fangbridge.agents` assente in checkout: `.gitignore` `agents/`
   non ancorato nascondeva `src/fangbridge/agents/` (sorgente stdlib
   173 righe, nessun segreto). Fix: `/agents/` ancorato a root e
   moduli tracciati.
3. Fase33 memory server: colonne additive R4 portano `memories` a
   19 colonne, INSERT posizionale 14 valori rotto ovunque. Fix:
   `_UPSERT_MEMORY` con lista colonne esplicita.
4. Fase34 sandbox: esistenza bind controllata prima della
   sensibilita', in CI `~/.ssh` inesistente dava "inesistente" non
   "rifiutato". Fix: sensibile prima, fail-closed piu' forte.
5. Fase43/48: catalogo/profili locali gitignored; Fase48 saltava.
   Fix: fallback fixture `config/examples` (Fase147) arricchita con
   `enabled`/`disabled` sanitizzati e sincronia verificata Fase147;
   niente skip, conteggi/stati/disabled assertati anche in CI.
6. Fase35: test assumeva `warn_return_any` su tutti gli override,
   ma il ratchet legacy R7 e' un override separato nominato. Fix:
   assert preciso su override strict lotto 1 + ratchet nominato.
7. SessionStore: sid a risoluzione secondo, collisioni in salvataggi
   rapidi; parent DB non creato. Fix: suffisso uuid, makedirs parent.

8. Coverage: subset storico ~15% sotto gate 19,5 per crescita
   denominatore src, non regressione. Fix: subset allargato ai
   test vNext/lazy gia obbligatori in CI (misurato 34% checkout pulito locale),
   gate invariato. Soak Fase126 reso deterministico con clock/sleep
   iniettati: sotto coverage la prima iterazione superava 10ms e
   il deadline reale tagliava le iterazioni attese.

Test148 regressioni mirate, aggiunto a CI. Conteggio76/62
invariato, shadow non promossi, pinning esclusa.
Rollback revert commit148 (agents torna untracked locale).
