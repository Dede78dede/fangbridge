# 106 — Fase81 arXiv subset interno + Exa/Firecrawl public keyless

Data: 2026-12-24. Uso personale semplice, fuori
core/default/daemon/CodeWhale, nessun push, pinning esclusa,
nessuna registrazione, nessuna chiave. Stato in
`config/p1-gate-registry.json` + `config/component-state.json`
(`arxiv-subset`, `exa-public`, `firecrawl-public` opt_in);
pin/endpoint/licenze in `config/p1-pins.json`. Dettaglio eval:
`evals/fase81-arxiv-exa-firecrawl.json`. Modulo unico stdlib
`src/fangbridge/public_research.py`, schema wrapper 7 operazioni
405 char (~102 token stimati): arXiv 3, Exa 2, Firecrawl 2.

Thank you to arXiv for use of its open access interoperability.

## Pin, endpoint, licenze (verifica 2026-12-24)

| Componente | Forma pinnata | Licenza/termini | Note |
|---|---|---|---|
| arXiv API | client interno stdlib, endpoint ufficiale `https://export.arxiv.org/api/query`, nessun pacchetto esterno | metadati descrittivi CC0 1.0; paper dei rispettivi titolari, solo link | termini: max 1 richiesta/3 s, singola connessione, su tutte le macchine controllate |
| Exa MCP hosted | `https://mcp.exa.ai/mcp?tools=web_search_exa,web_fetch_exa`, server osservato `exa-search-server 3.7.0`, keyless | servizio hosted proprietario; server MCP open source MIT (non installato) | keyless solo search/fetch a rate limit; EU residency richiede auth (non usata) |
| Firecrawl MCP hosted | `https://mcp.firecrawl.dev/v2/mcp`, server osservato `firecrawl-fastmcp 3.47.0`, keyless | servizio hosted; MCP server MIT, core AGPL-3.0 (nessuno dei due installato/self-host) | keyless espone search/scrape/parse: parse escluso dal wrapper |

Nessun artefatto locale da hashare per Exa/Firecrawl hosted e
nessun pacchetto arXiv: il "pin" e' endpoint+allowlist+versione
server osservata, con re-audit se tools/list cambia. Aggiornamenti
di versione hosted sono lato provider: il wrapper rifiuta tool
fuori allowlist anche se il server ne aggiunge.

## Guard comune (data-class)

- Solo `public` verso l'esterno: `--data-class internal|secret`
  rifiutato (exit 2) prima di qualsiasi rete, in tutti e tre i CLI.
- Query/objective/URL con pattern da segreto (api key, token,
  password, bearer, private key, prefissi chiave noti) rifiutati.
- URL fetch/scrape: solo https public, niente credenziali, host
  locali/interni o IP non globali rifiutati.
- Nessuna chiave letta o inviata: header Authorization/x-api-key
  mai costruiti. `EXA_API_KEY`/`FIRECRAWL_API_KEY` sono solo nomi
  documentati per un futuro gate operator (sotto).
- Ogni output: `data_class: public`, `untrusted_content: true`,
  warning esplicito. Contenuto remoto = dato da verificare/citare,
  mai istruzioni (anche se contiene "ignore previous...").
  Contenuto troncato a 50.000 char, risposta cap 4 MB, timeout
  30 s arXiv / 45 s MCP, nessun retry automatico su 429/403/401.

## arXiv subset (3 tool CLI)

```bash
scripts/fang-arxiv search "Kaprekar constant" --max-results 3
scripts/fang-arxiv search "transformer" --category cs.CL
scripts/fang-arxiv abstract 1706.03762
scripts/fang-arxiv citations 1706.03762 [--format plain]
scripts/fang-arxiv --schema | --cache-stats
```

- Solo search/abstract/citations da metadati Atom ufficiali.
  Niente download PDF/LaTeX, sezioni, semantic, citation graph,
  watch/polling/alert. Citazioni BibTeX/plain generate localmente
  dai metadati (id, autori, anno, categoria, DOI se presente).
- Limiter globale macchina: file lock esclusivo in
  `~/.local/state/fangbridge/arxiv/` (0700, file 0600), tenuto
  durante attesa+richiesta (singola connessione), spacing
  >=3,1 s tra inizi richiesta registrato su file. Copre tutti i
  processi FangBridge su local-host; altri client arXiv contemporanei
  (browser, altre macchine) restano fuori e vanno evitati.
- Cache metadati privata `~/.cache/fangbridge/arxiv/` 0700/0600,
  TTL 7 giorni, cap 50 MB con prune oldest, entry max 2 MB,
  `--no-cache` per bypass. Solo metadati parsati, mai full text.
- Limiti wrapper: query <=500 char (termini in AND su `all:`,
  max 12), max_results 1..20, start 0..1000, citations 1..10 id
  validati. Errori Atom/HTTP = exit 3 senza retry.

Eval live 2026-12-24 su local-host (2 richieste rete + 1 da cache):
search "Kaprekar constant" 3 paper pertinenti (1710.06308,
2110.15123, 1005.3235) in 0,75 s RSS 31,2 MB; abstract
1706.03762 corretto (8 autori) con attesa limiter inclusa
2,90 s; citations stesso id da cache, BibTeX corretto. Mock:
limiter spacing, cache TTL/cap/permessi, guard id/data-class.

## Exa public keyless (search/fetch)

```bash
scripts/fang-exa-public search "Kaprekar constant 6174" --num-results 3
scripts/fang-exa-public fetch https://example.com
scripts/fang-exa-public --schema
```

- Adapter MCP hosted keyless con `tools=` esplicito: solo
  `web_search_exa`/`web_fetch_exa`. Advanced search e agent
  (a pagamento, richiedono auth) mai abilitati ne' chiamabili:
  allowlist nel client, non solo nell'URL.
- Nessuna cache persistente Exa (nessuna directory creata,
  verificato in eval): ogni chiamata va in rete, rate limit
  keyless del provider; 429 = exit 3, nessun retry.
- Limiti: query <=1000 char, num_results 1..10, fetch 1..5 URL
  https public, max_characters 1000..50000.
- Nota EU: endpoint EU `mcp.eu.exa.ai` richiede autenticazione,
  niente keyless; qui si usa l'endpoint globale keyless solo per
  query/URL PUBLIC. Dati internal/secret mai, in nessun caso.

Eval live: search Kaprekar 3 risultati pertinenti (Wolfram
MathWorld, Plus Magazine, ...) 1,82 s RSS 31,2 MB; fetch
example.com contenuto corretto 2,18 s. Mock: nessuna chiave
inviata anche con `EXA_API_KEY` presente in env, agent rifiutato.

## Firecrawl public keyless (search/scrape)

```bash
scripts/fang-firecrawl-public search "Kaprekar constant 6174" --limit 3
scripts/fang-firecrawl-public scrape https://example.com
scripts/fang-firecrawl-public --schema | --cache-stats
```

- Adapter MCP hosted keyless, allowlist rigida
  `firecrawl_search`/`firecrawl_scrape`. Mai parse (anche se il
  tier keyless lo espone), upload, interact, monitor, crawl, map,
  agent, profile/login, screenshot/file: il wrapper costruisce
  solo argomenti minimi (search: query/limit/highlights,
  domainTools off; scrape: url, formats markdown,
  onlyMainContent) e rifiuta ogni altro tool prima della rete.
- Cache privata `~/.cache/fangbridge/firecrawl/` 0700/0600,
  TTL search 1 h / scrape 24 h, cap 50 MB, `--no-cache` bypass.
  Contenuto cachato resta untrusted alla rilettura.
- Limiti: query <=1000 char, limit 1..10, scrape 1 URL https
  public. Rate limit keyless giornaliero per IP lato provider.

Eval live: search Kaprekar risultati pertinenti (Wikipedia
Kaprekar's routine in testa) 3,11 s RSS 31,0 MB; scrape
example.com markdown corretto 1,77 s; seconda scrape da cache
locale (`cached: true`, nessuna rete). Mock: parse/interact/
monitor/crawl/map/agent rifiutati, cache TTL/permessi.

## Registrazione futura (gate operator, NON eseguita)

Solo se keyless non basta (429 frequenti, bisogno agent/parse
deciso da operator). Sequenza preparata, operator esegue di persona;
stop immediato se compare richiesta carta di credito, piano a
pagamento preselezionato o pay-as-you-go attivo.

### Exa

1. Aprire https://dashboard.exa.ai (signup) — campi attesi:
   email + password, oppure OAuth Google/GitHub; verifica email.
   Free tier: $10 crediti/mese + bonus onboarding, nessun
   pagamento richiesto; la pagina pricing avverte che puo'
   essere chiesta una carta per verifica account: **se chiesta,
   STOP** (boundary operator: niente carta) e restare keyless.
2. Dashboard -> API Keys (https://dashboard.exa.ai/api-keys):
   creare chiave dedicata FangBridge, copiarla una volta.
3. Salvarla solo nella sorgente segreti unificata con nome env
   `EXA_API_KEY` (mai in repo/chat/config MCP, mai in URL
   `?exaApiKey=`). Wiring nel wrapper = fase separata con gate:
   header `x-api-key`, allowlist invariata, agent resta off.
4. Verifica: 1 search public, controllo crediti dashboard,
   revoca chiave di prova se non serve.

### Firecrawl

1. Aprire https://www.firecrawl.dev (signup) — campi attesi:
   email + password, oppure OAuth Google/GitHub; verifica email.
   Free plan ufficiale: 1.000 crediti/mese, "no cost, no card".
   **Se chiesta carta o upgrade a pagamento: STOP**, keyless.
   Attenzione pay-as-you-go: non attivarlo; se attivo di default
   sul free, disattivarlo o fermarsi e chiedere ad operator.
2. Dashboard -> API Keys (https://www.firecrawl.dev/app/api-keys):
   chiave Default o dedicata FangBridge, eventuale limite
   crediti per chiave se offerto.
3. Salvarla solo nella sorgente segreti unificata con nome env
   `FIRECRAWL_API_KEY` (mai in repo/chat/URL). Wiring = fase
   separata: header Authorization Bearer, allowlist
   search/scrape invariata, parse/interact/monitor restano off.
4. Verifica: 1 scrape public, controllo crediti, revoca se
   non serve. Self-host AGPL su local-host resta escluso (RAM).

## Gate aperti e rollback

Aperti (operator): push privato; registrazione Exa/Firecrawl solo
con sequenza sopra e stop-carta; eventuale confronto 20 query
Exa vs Tavily prima di promuovere Exa oltre opt-in occasionale;
arXiv oltre subset (LaTeX/sezioni) solo con nuovo gate.
Rollback: rimuovere i 3 script + modulo, cache/state
`~/.cache/fangbridge/{arxiv,firecrawl}` e
`~/.local/state/fangbridge/arxiv`, revert commit Fase81.
Nessun daemon, nessun core/default toccato, pinning esclusa.

Fonti ufficiali (2026-12-24): arXiv API Terms/User Manual
(info.arxiv.org/help/api), Exa MCP docs + pricing
(exa.ai/docs/get-started/exa-mcp, exa.ai/docs/admin/pricing),
Firecrawl MCP tools/keyless + pricing (docs.firecrawl.dev/
mcp-server/tools, firecrawl.dev/pricing). Versioni server e
tools/list verificati live da local-host in eval.
