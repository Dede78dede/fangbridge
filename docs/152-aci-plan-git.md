# 152 — ACI shadow / Plan-Act opt-in / Git proposal

Data: 26 dicembre 2026. Implementazione idee utili doc151, shadow/opt-in,
nessun push/promozione live, pinning esclusa.

## Implementato

- `src/fangbridge/aci_plan_git.py` + `scripts/fang-aci-plan-git`:
  - ACI ridotto shadow: `view` max100 righe numerate, `search`
    letterale cap50 hit, `edit-check` su copia in memoria con
    lint-guard Python/JSON/TOML e diff preview; originale mai scritto,
    file sensibili per nome (`.env`/secret/credential/token/pem/key/
    pinning/password) rifiutati in view/search/edit-check.
  - Plan/Act opt-in: `plan-template`/`plan-validate` piano JSON
    strutturato (title/objective/data_class/steps action-files-verify-
    rollback/risks/approval); `ready_to_act` solo piano valido +
    `approval.operator_ok=true`. Nessun daemon/UI/secondo stato: Plan
    nativo CodeWhale resta il confine, hook fail-open dichiarato.
  - Git proposal opt-in: `git-proposal` diff stat, file committabili,
    pinning/sensibili esclusi dichiarati, messaggio suggerito,
    checklist test/cohesion/leak/gate. Mai auto-commit/merge/push.
  - `ab-offline`: proxy deterministico caratteri view100 vs file
    integrale e search50; sintetico dichiarato, non outcome reale.
- Catalogo 78→81: `aci-feedback` shadow B, `plan-act-structured`
  opt_in, `git-proposal` opt_in; componenti 63→64 `aci-plan-git`
  shadow; owner mapping lazy, cohesion docs80–152, CI test152.
- Doc151 analisi importata in repo.

## Scartato/rimandato (doc151)

Skill alias ACI, auto-commit/merge, browser Computer Use generico,
sandbox Docker intero agente, full-duplex, cloud/Canvas: duplicazioni
o sproporzionati RAM/token/sicurezza uso personale.

## Gate promozione

ACI/Plan/Git restano shadow/opt-in. Promozione solo A/B outcome reali
≥25/variante, zero critici, beneficio misurato token/errori/accettazione,
gate operator. Git commit/push sempre conferma operator separata.
Rollback: revert commit Fase152.

## Verifiche Fase152

- Pytest Fase152+150+149+142+139+76: 27 passed.
- Mypy `aci_plan_git.py`: Success 1 file.
- Discover audit 81 voci findings[]; cohesion findings[] docs80–152.
- Partition A33/B13/C20/D15=81 sum_ok, reconciliation unmapped[].
- A/B offline sintetico: view100 4.325 caratteri vs file integrale
  25.438 (-83,0% proxy token), search50 hit50/2.438 caratteri.
  Non outcome reale: nessun record ledger sintetico inquinante.
- Git proposal su repo reale: pinning esclusa dichiarata,
  auto_commit=false, auto_push=false.
