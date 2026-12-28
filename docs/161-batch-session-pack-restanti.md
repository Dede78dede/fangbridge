# Fase161 — Batch 8 task session-pack restanti (2026-12-26)

Batch sequenziale autorizzato da operator fino a completamento, verifica sua
finale. Esclusi frontend/OpenRouter gia chiusi qualita1. Nessuna
registrazione, spesa, DB merge reale, push, promozione o segreto esposto.
Outcome NON registrati: qualita/critici per task o batch li decide operator
dopo questo recap. HEAD base d088ca3, dirty solo pinning esclusa.

## 1. cohesion-triage-reale [internal/flash]
- `fang-discover audit`: entries81, live21 opt_in32 shadow13 blocked11
  excluded4, findings[] ok.
- `fang-cohesion-check`: findings[] ok, componenti64, core-lite
  Engram/codebase-memory/fangbridge-contract, profili locali.
- Triage: nessun finding dimostrato, nessuna proposta fix. Shadow resta
  shadow, heavy non necessario.

## 2. mypy-ratchet-modulo [internal/pro]
- Ratchet legacy 4 moduli: kaprekar_rag569, discrete_opt263,
  skill_registry242, public_research675 righe.
- Misura mypy2.5.0 senza override ratchet: discrete_opt 8 errori
  (7 no-untyped-def, 1 type-arg); skill_registry 6 errori type-arg.
- Fix verificato SOLO su copia /tmp: `dict` -> `dict[str, Any]` 6 firme +
  import Any dopo __future__; py_compile ok, mypy Success 1 file.
  Import da ordinare in stile repo all'applicazione.
- Non applicato/committato: gate task commit solo conferma operator.
  Proposta: applicare fix skill_registry, rimuovere modulo dal ratchet,
  test mirati, commit separato dopo ok operator.

## 3. memory-merge-plan-review [internal/flash]
- `fang-memory-merge plan` read-only: source fangbridge.db 2021 righe,
  target memory.db 3365, new_by_hash97, duplicate1924, topic_conflicts0,
  physical_delete=false, real_apply=false.
- Review: piano coerente, conflitti0; apply reale non eseguito.
  Gate resta backup600+integrity+conteggi+rollback+conferma operator.
  Valore: 97 righe nuove su 2021, dedup alto; merita gate solo se operator
  vuole memoria unificata, non urgente.

## 4. aci-snapshot-search [public/flash]
- ACI search docs `data_collection`: files_scanned204, hit9 cap50 non
  raggiunto; finding reale: doc153/155 dicono impostare deny, doc159
  dimostra deny gia canonico free-pool PUBLIC.
- ACI view doc159 prime20 righe ok; edit-check copia diff0 lint[] ok,
  originale mai scritto, applied=false.
- ACI shadow utile per feedback limitato; promozione solo outcome reali.

## 5. plan-provider-registration [public/flash]
- Piano JSON Inferway creato e `plan-validate`: ok=true, errors[],
  operator_ok=false, ready_to_act=false. Primo validate ha respinto step
  senza files: gate funziona.
- Step: operator verifica no-card/EU/privacy stop se carta; operator crea
  account/chiave in fonte segreti600 mai chat; smoke PUBLIC
  streaming/tool/usage, rollback alias disabled/revoca chiave.
- Nessuna registrazione eseguita.

## 6. git-proposal-diff-reale [internal/pro]
- `git-proposal` su diff reale base: changed solo pinning, committable[],
  excluded_pinning ed excluded_sensitive dichiarati, suggested_message
  nessuna modifica committabile, auto_commit=false auto_push=false.
- Checklist test/cohesion/leak/pinning/commit-push gate separati.
  Proposta corretta: pinning mai nel commit.

## 7. maintenance-outcome-review [internal/flash]
- Timer fangbridge-manutenzione active, ultimo trigger 2026-12-25
  04:38 CET, prossimo 2026-12-26 04:37 CET; service Result=success.
- Config maintenance_daily_only=true, paid_fallback=false.
- Ledger free-pool 6 call tutte maintenance public: success quality
  2026-12-23 Groq e 2026-12-25 OVH; 4 transport error 23/24 dic.
  Breakers0. Nessun uso reale task, nessun monitor nuovo.
- Decisione evidenza: daily free-only funziona a cadenza, affidabilita
  provider intermittente; T0 gate non chiudibile su soli successi
  maintenance, serve uso reale/outcome qualita.

## 8. dsh-public-compare-opzionale [public/dsh_shadow]
- Skip dichiarato: DSH fermo di default, operator non ha scelto confronto
  in questo batch. Nessun external-consent, connect, launch o costo.
- Evidenza precedente Fase149: launcher piu lento/RAM costo UNKNOWN,
  ACP fail credenziale, nessun beneficio dimostrato.

## Verifica finale operator richiesta
Per ogni task 1-7 e skip8: outcome ok/fail, qualita0..1, critico si/no,
oppure qualita/critico unico batch. Solo dopo record outcome uso-reale.
Domande gate separate: applicare fix mypy skill_registry? memory merge
apply reale? registrazione Inferway da operator?
