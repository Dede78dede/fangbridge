# 217 — Piano212 Fase1 debito test CI: manifest + lotto1 critico

Data 2026-12-28. Prima finestra Fase1, niente big-bang, fail_under
coverage invariato (sale solo per misura allargata, regola ci.yml).

## Manifest

`scripts/fang-ci-manifest generate|check` +
`config/ci-test-manifest.json`: classifica ogni `tests/test_*.py`
(355) per in_ci gate/coverage e categoria euristica dichiarata
(critical52 behavior210 historical75 slow_flaky14 obsolete4).
Check fallisce se manifest e ci.yml divergono: fine drift conteggi
a mano (baseline doc212 82/345, ora in_ci_any102/355, fuori253).

## Lotto1 critico hermetico in gate CI

10 file, 47 test verdi su local-host ~9,4s, niente rete/home (fix
test_security path ~/.deepseek -> parents[1]/src):
capability_discovery, fase60 free_router, fase64 router, fase76
cohesion, fase77 budget_policy, fase82 discoverability, fase85
discovery_quality, fase87 sandbox_quota, meta_router, security.
Aggiunti solo lista gate, non coverage (misura separata finestra
successiva). test_fase217 in entrambe le liste CI.

## Scelta importante operator: matrice Python onesta

pyproject requires-python >=3.11, classifier 3.11-3.14, CI solo
3.12/3.13. Opzioni: (a) aggiungere 3.11 a CI se dev-lock compatibile
e restringere classifier a 3.11-3.13 finche 3.14 non provato in CI;
(b) restringere classifier/requires a 3.12/3.13 dichiarati;
(c) aggiungere anche 3.14 (CI piu lenta, local-host gia 3.14 locale).
Raccomandazione Muse: (a) prima prova dev-lock 3.11 in finestra
dedicata, nessuna promessa 3.14 senza CI. Non deciso qui.
Rollback: rimuovi lotto1 da ci.yml e rigenera manifest.
