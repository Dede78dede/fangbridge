# ARCHITECTURE — FangBridge

## Perimetro documentale

Questa pagina riassume il modello architetturale dichiarato nei registri del repository. Non descrive lo stato dei processi installati né trasforma una voce catalogata in una capacità attiva. Per conteggi, consultare [CATALOG-STATUS](CATALOG-STATUS.md); per le fonti macchina, usare i registri canonici `config/tool-catalog.json` e `config/component-state.json`.

## Fonti canoniche e responsabilità

`config/tool-catalog.json` è la fonte canonica per le voci del catalogo e i relativi campi `id`, `state`, `kind`, `when`, `command`, `data_classes`, `cost`, `ram_mb`, `schema_tokens`, `tags`, `doc` e `gate`. `config/component-state.json` è la fonte canonica per le voci componente e i campi `id`, `state`, `detail` e `doc`. Sono registri distinti con finalità diverse; i loro totali non vanno sommati né presentati come lo stesso inventario.

I documenti narrativi spiegano contesto e semantica. Non prevalgono sui valori macchina dei registri. Le cronache numerate sotto `docs/` conservano decisioni e misure storiche; le loro dichiarazioni valgono per la fase e la data indicate, non come stato corrente automatico.

## Semantica degli stati

- **`live`**: voce marcata disponibile nel perimetro e alle condizioni indicate nel registro. Non significa che ogni installazione la esegua o che l'uso sia universale.
- **`opt_in`**: richiede abilitazione o selezione esplicita; non appartiene al default solo perché catalogata.
- **`shadow`**: voce in osservazione o valutazione; non è promossa al percorso normale e non va descritta come live.
- **`blocked`**: uso impedito finché la condizione di blocco non viene risolta nel processo previsto.
- **`excluded`**: fuori dal perimetro d'uso selezionabile descritto dal catalogo.

Le categorie sono distinte. La presenza di un componente o di un adapter nel registro non prova installazione, raggiungibilità, autorizzazione o uso effettivo. Promozioni e cambiamenti di gate non sono implicati da questa documentazione.

## Componenti e confini

L'architettura documentata segue un nucleo ridotto e capacità governate da inventario, condizioni di attivazione e limiti dichiarati. Il catalogo include componenti con differenti stati, comprese voci shadow e opt-in. Meta-router, executor e BrowserUse non sono capacità live universali: le voci omonime o correlate sono soggette agli stati e alle condizioni dei registri.

Per il dettaglio dello stato di ogni voce fare riferimento direttamente ai registri, non a una lista riassuntiva non sincronizzata.
