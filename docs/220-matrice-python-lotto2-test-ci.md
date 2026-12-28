# 220 — Piano212 Fase1: matrice Python onesta + lotto2 test CI

Data 2026-12-28. Scelta raccomandata applicata (alternative in doc217):
CI Python 3.12/3.13/3.14, classifier 3.12/3.13/3.14,
requires-python >=3.12, ruff target py312. Motivi: dev-lock
numpy2.5.5 richiede >=3.12; host local-host Python3.14.4 gia esercita la
suite localmente; 3.11 (tomllib/StrEnum basterebbero al core) NON
dichiarato finche dev-lock/CI non lo provano: promessa onesta >
compatibilita aspirazionale. Se operator vuole 3.11: finestra dedicata
dev-lock compatibile + job CI, poi classifier/requires si allargano.

## Lotto2 critico fuori CI -> gate

14 file gateway/router critici fuori CI (manifest Fase217) ora in
lista gate: gateway, gateway_advanced/edge/fallback/final3/
final_push/more/push, integration_gateway_fallback,
router_advanced/async/final3/learn/more. Path hermetici
parents[1] (niente ~/.deepseek). Test router stale aggiornati al
contratto vNext: overlay `learned`, `weights={}` legacy vuoto,
catalogo intent unico (niente tassonomia locale resuscitata).
Manifest rigenerato: batch2 in fang-ci-manifest check.
Coverage fail_under invariato; lotto2 solo gate, non coverage.
Rollback: rimuovi lotto2 da ci.yml, rigenera manifest, matrice
torna 3.12/3.13 (classifier/requires coerenti a ritroso).
