# Catalogo e stato

## Fonti canoniche

I registri JSON versionati sono l'autorità per il contenuto e lo stato dichiarato:

- `config/tool-catalog.json`: catalogo delle capacità e dei comandi, inclusi stato, condizioni, classi dati, costo, limiti, documentazione e gate.
- `config/component-state.json`: stato dei componenti e relativa motivazione/documentazione.

I registri rappresentano inventari separati. I conteggi delle due fonti non sono intercambiabili. Questo documento fornisce una fotografia dei conteggi presenti nel commit e collega alla semantica; il test `tests/test_public_docs_antidrift.py` confronta automaticamente i valori stampati con i JSON.

## Conteggi dichiarati nel commit

| Stato | Voci catalogo (`tool-catalog.json`) | Componenti (`component-state.json`) |
|---|---:|---:|
| Totale | 129 | 110 |
| `live` | 21 | 18 |
| `opt_in` | 32 | 15 |
| `shadow` | 61 | 60 |
| `blocked` | 11 | 12 |
| `excluded` | 4 | 5 |

Questi numeri sono conteggi di voci nei registri, non conteggi di processi attivi, installazioni, server raggiungibili o capacità disponibili in ogni ambiente. Aggiornare i valori pubblicati nello stesso diff quando cambiano i registri; il test anti-drift fallisce se non coincidono.

## Significato operativo dei campi di stato

- **`live`**: dichiarato disponibile nel perimetro descritto dai campi del registro; non garantisce uso universale, avvio su ogni macchina o assenza di condizioni.
- **`opt_in`**: richiede scelta o abilitazione esplicita. Non equivale a un default.
- **`shadow`**: osservazione o valutazione senza promozione al percorso normale. Non va presentato come live.
- **`blocked`**: non utilizzabile finché il blocco registrato non viene risolto secondo le condizioni previste.
- **`excluded`**: esplicitamente escluso dal perimetro selezionabile. Non è un'alternativa opt-in.

Il valore `state` nei rispettivi registri resta la fonte della classificazione di ciascuna voce. Nessuna voce cambia stato per effetto della documentazione.

## Documentazione di fase

I file `docs/[numero]-*.md` sono cronache di fasi e possono includere conteggi, nomi, prove, piani e stati riferiti a date precedenti. Consultare tali dettagli nel loro contesto temporale. Non sovrascrivono i registri correnti e non costituiscono prova di una capacità live oggi.

Gli script `scripts/fang-capability` e `scripts/fang-governance` sono riferimenti a strumenti del repository; la loro presenza non sostituisce la lettura dei JSON per i conteggi pubblicati in questa pagina.
