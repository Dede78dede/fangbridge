# Matrice API

La fonte machine-readable è [`config/api-matrix.json`](../config/api-matrix.json). Inventaria record API, provider, GPU, tool, MCP e API pubbliche. Il registro leggibile generato è [`docs/262-registro-matrix-api.md`](262-registro-matrix-api.md), con riconciliazione dell’inventario, viste per stato e owner e dettagli delle entry.

## Verifica e generazione

Dalla radice del repository, eseguire:

```bash
scripts/fang-api-matrix check
```

Il check valida l’inventario generato e il registro salvato, confronta gli ID canonici senza dipendere dal loro ordine, confronta il conteggio delle API pubbliche e verifica che il Markdown generato corrisponda al JSON salvato. Gli ID delle entry `secret_name` e `env_reference` dipendono dal runner e sono esclusi dal confronto degli ID canonici; le entry restano soggette a validazione.

Per rigenerare intenzionalmente registro e report, eseguire:

```bash
scripts/fang-api-matrix generate
```

La generazione scrive sia `config/api-matrix.json` sia `docs/262-registro-matrix-api.md`; verificare entrambe le modifiche prima di conservarle.

## Gestione dei dati

Il registro conserva i nomi delle chiavi, mai i valori delle credenziali. Quote, reset e scadenze sconosciuti restano esplicitamente `UNKNOWN`. La matrice è un inventario: non registra account né effettua chiamate ai provider.
