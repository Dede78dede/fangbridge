# FangBridge — stato pubblico e guida

Questa pagina descrive l'assetto documentale corrente del repository. Non certifica che tutte le voci di catalogo siano abilitate o in esecuzione. La fonte canonica per lo stato è `config/tool-catalog.json` insieme a `config/component-state.json`; i conteggi pubblicati e verificati automaticamente sono in [CATALOG-STATUS](CATALOG-STATUS.md).

## Stato corrente

Il catalogo contiene 129 voci: 21 `live`, 33 `opt_in`, 61 `shadow`, 10 `blocked` e 4 `excluded`. Il registro dei componenti contiene 110 voci e mantiene una propria classificazione. Questi numeri descrivono inventari e dichiarazioni nel repository, non processi attivi sulla macchina dell'utente.

`live` identifica una capacità dichiarata disponibile nel perimetro previsto dal registro. `opt_in` richiede una scelta esplicita. `shadow` indica valutazione o osservazione senza promozione al percorso normale. `blocked` impedisce l'uso fino alla rimozione della condizione di blocco. `excluded` indica una voce esclusa dal perimetro operativo. Questi stati non sono sinonimi e non autorizzano un passaggio automatico tra categorie.

## Come orientarsi

- [ARCHITECTURE](ARCHITECTURE.md) descrive i principi e i confini architetturali documentati.
- [CATALOG-STATUS](CATALOG-STATUS.md) riporta le fonti canoniche, i conteggi e il significato degli stati.
- [PROJECT](PROJECT.md) conserva una fotografia storica del progetto, con i numeri e le versioni originali marcati come non correnti.

## Avvio e installazione

Le istruzioni storiche di installazione e avvio presenti nelle sezioni successive del repository non sono una procedura di installazione corrente certificata. Prima di usare comandi operativi, verificare configurazione, prerequisiti e stato nell'installazione di destinazione.

## Fotografia storica: FangBridge v4.10

I contenuti seguenti provengono da una descrizione precedente del progetto. Versioni, conteggi, provider, nomi di componenti, servizi e istruzioni non rappresentano lo stato corrente verificato.

Ubuntu-native AI agent system with 36 MCP servers, 9 LLM providers (all free), cognitive memory, 13 autonomous Hands, D-Bus integration, and real-time dashboard.

### Architettura storica

```
User → Prompt Optimizer → Semantic Router → Smart Router(26 rules)
     → Memory v6 (FTS5+RRF+TwoTrace) + Engram Graph
     → Gateway v11 (async ensemble, 9 providers)
     → Audit → Memory Store → Engram Save
```

### Componenti e provider storici

Le tabelle e i conteggi della pagina precedente sono stati rimossi dalla descrizione corrente; l'elenco seguente è mantenuto solo come contesto storico. I provider e le modalità di accesso qui nominati non costituiscono disponibilità corrente o indicazione di gratuità.

- L'architettura storica elencava server per memoria, codice, autonomia, sistema, diagnostica, routing e governance.
- L'elenco storico dei provider includeva DeepSeek, Groq, Gemini, Phi-4, OpenRouter, NVIDIA DGX, OllamaFreeAPI e GPT4Free.

### Istruzioni storiche

I seguenti comandi sono stati pubblicati in una documentazione precedente e possono non corrispondere al packaging o ai servizi correnti:

```bash
pip install --break-system-packages onnxruntime dbus-fast numpy
systemctl --user start fangbridge-autostart.service
python3 ~/.deepseek/mcp-servers/fangbridge_tui_live.py
deepseek-tui
```

L'elenco storico di ottimizzazioni Ubuntu, servizi, timer e percorsi `~/.deepseek/` è conservato nei documenti di fase e non va interpretato come configurazione attuale.

### Test e costi storici

Le indicazioni precedenti di 26/26 test e di costo mensile pari a zero erano dichiarazioni storiche, non risultati verificati da questa pagina. I test anti-drift correnti verificano documentazione e registri, non l'esecuzione dei componenti né i costi dei provider.
