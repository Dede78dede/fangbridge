# ARCHITECTURE — FangBridge

## Perimetro documentale

Questa pagina descrive il modello architetturale dichiarato nei registri e nei documenti pubblici; non descrive processi installati o una sessione runtime corrente. Una voce catalogata non prova installazione, raggiungibilità, autorizzazione o uso effettivo. Per i conteggi vedere [CATALOG-STATUS](CATALOG-STATUS.md); le fonti macchina sono `config/tool-catalog.json` e `config/component-state.json`.

## Fonti canoniche e responsabilità

`config/tool-catalog.json` è la fonte canonica per le capability e i campi `id`, `state`, `kind`, `when`, `command`, `data_classes`, `cost`, `ram_mb`, `schema_tokens`, `tags`, `doc` e `gate`. `config/component-state.json` è la fonte canonica per i componenti e i campi `id`, `state`, `detail` e `doc`. Sono registri distinti: i loro totali non vanno sommati né presentati come lo stesso inventario.

I documenti narrativi spiegano contesto e semantica, ma non prevalgono sui valori macchina. Le cronache numerate sotto `docs/` valgono per la fase e la data indicate e non dimostrano lo stato runtime attuale.

## Semantica degli stati

- **`live`**: voce marcata disponibile nel perimetro e alle condizioni indicate nel registro. Non significa che ogni installazione la esegua o che l'uso sia universale.
- **`opt_in`**: richiede abilitazione o selezione esplicita; non appartiene al default solo perché catalogata.
- **`shadow`**: voce in osservazione o valutazione; non è promossa al percorso normale e non va descritta come live.
- **`blocked`**: uso impedito finché la condizione di blocco non viene risolta nel processo previsto.
- **`excluded`**: fuori dal perimetro d'uso selezionabile descritto dal registro.

Gli stati globali di componente restano distinti da eventuali promozioni di singole celle. Una cella promossa non cambia da sola lo stato globale del componente né configura il default di CodeWhale.

## Modello

FangBridge è documentato come backend selettivo intorno a CodeWhale. Il percorso seguente è un modello dichiarato, non una prova di connessione o deployment runtime:

```mermaid
flowchart TD
    operator["Operatore"] --> codewhale["CodeWhale<br/>interfaccia agente"]
    codewhale --> core["core-lite<br/>component-state: live<br/>connessione runtime: non verificata"]
    core --> hooks["Hook budget/gate<br/>quando richiamati dal percorso"]
    hooks --> need{"Serve una capability oltre core-lite?"}
    need -->|No| local["Resta nel percorso già disponibile"]
    need -->|Sì, su invocazione esplicita| atlas["Capability Atlas + broker<br/>componente aggregato: shadow"]
    atlas --> admission{"Stato e gate canonici soddisfatti?"}
    admission -->|Sì, per la capability selezionata| capability["Uso specifico on-demand<br/>secondo stato e admission"]
    admission -->|shadow / opt_in / blocked / excluded| gated["Plan, gate operatore o deny<br/>nessuna attivazione implicita"]
```

La tabella usa gli ID del registro componenti per la sincronizzazione anti-drift. “Live” qui è uno stato dichiarato nel registro, non un esito runtime misurato.

## Componenti e confini

| ID canonico | Stato del componente | Ruolo e limite dichiarato |
|---|---|---|
| `core-lite` | `live` | Il dettaglio del registro dichiara tre server MCP nel default CodeWhale; il checkout pubblico non contiene `mcp.json` root, quindi la connessione runtime corrente non è verificata. |
| `core-7` | `opt_in` | Profilo dichiarato con diagnostics, meta-router e gateway; richiede selezione esplicita. |
| `capability-atlas` | `shadow` | Atlas e broker unico sono un componente aggregato shadow, non un servizio live generale né una promozione predefinita. |
| `meta-router` | `shadow` | Il componente omonimo resta shadow; la presenza del relativo codice o di una rotta non prova dispatch attivo. |
| `metarouter-mcp` | `shadow` | Adapter MCP shadow; l'abilitazione descritta passa da profilo e restart assistito. |
| `lazy-executor` | `shadow` | Il sorgente descrive un percorso one-shot con allowlist e admission; lo stato complessivo dell'executor resta shadow. |
| `ram-manager` | `shadow` | Componente di admission/limiti risorsa; non implica un manager residente attivo. |
| `lane-allocator` | `shadow` | Stato globale shadow; le celle promosse sono eccezioni documentate separate e non promuovono l'allocatore nel suo insieme ([dettaglio](219-promozione-internal-discovery-eccezione-latenza.md)). |
| `capability-passport` | `shadow` | Passaporto e readiness non promuovono capability automaticamente. |
| `unified-ledger` | `shadow` | Il dashboard descritto è read-only; il componente aggregato resta shadow. |
| `footprint-safe` | `shadow` | Il sorgente documenta un percorso di recupero read-only circoscritto; non è una garanzia globale di safe-mode ([dettaglio](222-footprint-pss-safe-mode.md)). |
| `webui` | `excluded` | WebUI legacy, fuori selezione e non importata secondo il registro. |
| `webui-readonly` | `shadow` | Variante distinta: arm inerte, manuale/opt-in, loopback e solo PC secondo la documentazione; non è prova di un'istanza attiva ([dettaglio](255-webui-manifest-arm-w2.md)). |
| `browser-use-shadow` | `shadow` | Sandbox BrowserUse sperimentale e gated; senza upstream LLM e relativi parametri il runner `run` documentato si blocca senza eseguire ([dettaglio](261-browseruse-sandbox-syncthing.md)). |
| `monty-sandbox` | `shadow` | La documentazione dichiara bloccato l'uso diretto di BrowserUse; Monty è l'alternativa governata, non una promozione di BrowserUse ([dettaglio](250-monty-sandbox-reverse-quarantena.md)). |
| `gateway-patterns` | `shadow` | Pattern locali dichiarativi; il documento di fase specifica che non introduce un gateway residente. |

Il registro `component-state.json` non contiene un componente autonomo con ID `gateway`. La capability `vnext-r5-gateway` è `opt_in` nel catalogo, `gateway-patterns` è un componente `shadow` e il profilo `core-7` è `opt_in`: nessuna di queste voci dimostra un gateway runtime live o il suo uso nel core-lite. Il contenuto dei due registri va consultato separatamente.

Le promozioni per cella descritte per l'allocatore e le viste del ledger non cambiano gli stati aggregati `lane-allocator` e `unified-ledger`, entrambi `shadow`. Analogamente, il percorso read-only di `footprint_safe.py` è documentato e implementato in quel percorso, ma questa pagina non lo estende a ogni componente o modalità di esecuzione.

Meta-router, executor e BrowserUse non sono capacità live universali: stati e condizioni vanno letti per l'ID canonico e per il percorso invocato. La presenza nel catalogo non equivale ad attivazione.
