# 163 — Gate chiusura: mypy, memory merge, freelm A/B, maintenance, outcome

Data: 2026-12-26. operator ha autorizzato completare tutto il possibile,
escludendo le registrazioni che deve fare lui (doc164), e dichiarare la
chiusura della fase di sviluppo solo sulle evidenze (doc165).

## Mypy skill_registry: ratchet rimosso

- Annotazioni `dict` generiche sostituite con `dict[str, Any]` /
  `list[dict[str, Any]]` / `dict[str, float]` in
  `src/fangbridge/skill_registry.py`.
- `fangbridge.skill_registry` rimosso dall'override ratchet legacy in
  `pyproject.toml`; restano nominati kaprekar_rag, discrete_opt,
  public_research.
- Test aggiornati Fase35/Fase125: il ratchet non deve più contenere
  skill_registry.
- Verifica locale quality-venv Python3.14.4, mypy2.5.0: Success su
  skill_registry + memory_merge; test Fase163+93+69+125+35: 33 passed.

## Memory merge reale applicato

Comando governato nuovo:

```bash
scripts/fang-memory-merge plan
scripts/fang-memory-merge apply-real --confirm-operator
```

`apply_real` crea backup SQLite e copia di lavoro in
`~/.local/state/fangbridge/` con permessi 600, inserisce solo hash nuovi,
verifica integrity e conteggi, normalizza journal e sostituisce il target
atomicamente. Nessun DELETE fisico. Se il WAL target non è vuoto si ferma.

Evidenza 2026-12-26 02:09 CET:

- source `data/fangbridge.db`: 2.021 righe;
- target prima `data/memory.db`: 3.365 righe;
- plan: 97 contenuti con hash assente dal target, 1.924 duplicati,
  0 conflitti topic;
- inseriti 86 hash unici (11 duplicati interni alla source);
- target dopo: 3.451 righe, integrity `ok`, nuovi hash residui 0;
- backup pre-merge 600:
  `~/.local/state/fangbridge/memory-before-merge-20261226-020913.db`;
- seconda copia pre-merge 600:
  `~/.local/state/fangbridge/memory-merge-result-20261226-020913.db.backup-20261226-020915`;
- rollback: fermare i servizi che usano il DB e ripristinare il backup
  nominato sopra `data/memory.db`, poi integrity_check.

Il merge è additive: non è stato fatto purge, non è stata fatta ingestione
transcript e non è stato introdotto vector DB residente.

## Freelm A/B PUBLIC contro free-pool

Stessi 3 prompt PUBLIC, risposta esatta richiesta: aritmetica, JSON,
capitale. Chiavi passate ai processi solo per nome dalla fonte 600;
nessun valore stampato. Freelm con `FREELM_KEYLESS=0`, ambiente figlio
minimo con sole chiavi provider nominate.

| Route | Esatte | Latenze ms | Totale ms | Mediana ms |
|---|---:|---:|---:|---:|
| free-pool public-second-opinion | 3/3 | 765, 3.109, 9.526 | 13.400 | 3.109 |
| freelm auto | 3/3 | 4.028, 5.820, 1.955 | 11.803 | 4.028 |

Freelm ha instradato su OpenRouter free in tutti e tre i casi. Qualità
pari sul campione minimo, totale leggermente inferiore ma mediana peggiore;
nessun vantaggio dimostrato sufficiente a sostituire free-pool, che resta
canonico per quota, breaker, ledger, classe dati e `data_collection=deny`
OpenRouter. Freelm resta opt-in shadow, non default e non emergency.

## Maintenance review

- Timer `fangbridge-manutenzione.timer` enabled/active waiting;
  prossima esecuzione 2026-12-26 04:37:10 CET.
- Ultima esecuzione 2026-12-25 04:38:44 CET: Result success,
  ExecMainStatus 0, MemoryPeak circa 96 MB.
- Config free-pool: `maintenance_daily_only=true`,
  `paid_fallback=false`.
- Ledger free-pool storico: 6 chiamate maintenance, 2 quality e
  4 error; nessuna chiamata non-maintenance registrata in quel ledger.
- Non è stata forzata una seconda manutenzione giornaliera. I gate
  temporali T0+3/T0+7/T0+14 restano residui da osservare, non chiusi
  artificialmente.

## Outcome reali di chiusura

Registrati nel ledger outcome solo task realmente eseguiti e verificati:
mypy skill_registry, memory merge reale, freelm A/B PUBLIC, maintenance
review e pacchetto registrazione operator. Qualità oggettiva del verifier di
chiusura, critico no. I task con variante deterministica control
contribuiscono a ridurre lo squilibrio control/treatment; non sono stati
creati outcome sintetici e la promozione resta non eleggibile finché non
ci sono 25 campioni validi per variante, beneficio misurato e gate operator.

## Cloud e DSH

- Cloud: nessun bisogno nominato dimostrato per Neon, Workers, B2 o
  Render in questa chiusura. Stato, memoria, backup locale e launcher
  loopback coprono il bisogno personale attuale; introdurre un secondo
  stato cloud sarebbe duplicazione e superficie dati aggiuntiva.
  Decisione: non necessario ora, solo bisogno nominato futuro.
- DSH: fermo shadow/opt-in. Nessun connect, external-consent, plugin
  import, bridge community o serve ACP in questa fase.
