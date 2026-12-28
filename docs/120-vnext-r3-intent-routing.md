# 120 — vNext R3 intent/routing unico

Data 2026-12-25. Nessun CodeWhale usato (divieto fino 2026-12-26),
nessun push, pinning esclusa.

## Finding verificati su HEAD a01eb39
FB-P1-ROUTER-008 confermato: hook 14 categorie locali, catalogo 18,
NEGATIONS dichiarata non applicata, version hardcoded 1.0.
FB-P1-INTENT-015 confermato: hook/catalogo/src-router tre classificatori;
src substring 10 domini. Meta-router riclassificava server separatamente
e accettava pre-route senza catalog_version.

## Fix
- `mcp-servers/intent_catalog.py` unica tassonomia 18 categorie, keyword
  hook integrate, `classify_route` schema fangbridge.intent-route/1:
  intents/routes score confidence matched/negated, ambiguous,
  low_confidence fallback safe-read, servers, provenance,
  catalog_version sha256 derivata contenuto.
- Negazioni con scope clausola/avversativa: "non email, ma paper"
  esclude email e conserva paper. Classificazione non decide security.
- Hook usa stessa API, nessuna copia locale; pre-route atomica con
  catalog_version/confidence/ambiguous.
- Meta-router `classify_intent/resolve_route` usa stessa route; health
  degrada soltanto. Pre-route accettata solo fresca, hash esatto,
  intents coerenti con live; intent propagati a cache safe-read.
- `src/fangbridge/core/router.py` adapter legacy domain/confidence sulla
  route canonica; learn overlay locale, catalogo non mutato.
- Discovery `route()` espone intent_route e usa intents come boost entro
  gate RAM/schema/classe/stato esistenti, max3 invariato.

## Residui R3/R4
Orchestrator contract 20/20, concurrency/cancellation globale e
fang_recursive naming restano da chiudere con eval reale; non dichiarati
completati. R4 memory/storage e' il prossimo blocco vNext.

Test `tests/test_fase120_vnext_r3.py`. Rollback revert commit.
