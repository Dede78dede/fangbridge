# 245 — Browser Use / Crawl4AI / Stirling PDF opt-in shadow gated

Data: 2026-12-28. Decisione operator: integrare in PC i tre candidati
dell'analisi doc244. Nessuno residente/default/live; shadow opt-in
occasionale, promozione solo per cella (>=10 coppie, beneficio >=10%,
qualita'/latenza/turni senza regressioni, zero critici, gate operator).

## Installazioni isolate su local-host (fuori repo, pin+hash in p1-pins)

| Tool | Forma | Versione/licenza | Disco | Stato |
|---|---|---|---|---|
| Browser Use | venv isolata | 1.0.12 MIT | 233 MB, freeze 60 | shadow, run bloccato |
| Crawl4AI | venv isolata, Chrome sistema | 0.9.7 Apache-2.0+attribuzione | 880 MB, freeze 96 | shadow PUBLIC |
| Stirling PDF | server.jar + Temurin JRE 25 isolata | v3.6.3 open-core/core MIT | 440 MB | shadow on-demand |

Java di sistema 11 e JRE 21 insufficienti (class file 69 = Java 25):
JRE Temurin 25.0.5.1+2 isolata, checksum verificato; jar SHA-256
verificato contro release GitHub. Nessun Docker, nessun daemon/timer,
core-lite invariato.

## Misure reali su local-host (PSS /proc smaps_rollup, probe sintetici/PUBLIC)

| Prova | Esito | Latenza | PSS picco | Confronto esistenti |
|---|---|---|---|---|
| Browser Use import/Agent | OK 1.0.12 | 5,7 s | 82,7 MiB | Playwright deterministico gia' opt-in PSS 419 MB misurato Fase80 |
| Browser Use run agente | **BLOCCATO** | — | — | modello scrive Python eseguito locale: sandbox non dimostrata |
| Crawl4AI pagina sintetica locale | success, markdown 106 char corretto | 7,3 s | 509,6 MiB | MarkItDown stesso HTML 2,1 s, stesso contenuto |
| Crawl4AI https://example.com/ | success 200, markdown 953 char | 6,9 s | 536,2 MiB | Firecrawl hosted keyless: contenuto equivalente, zero RAM locale |
| Stirling boot loopback | status 200 | boot 33 s | 376 MiB | nessun residente: spegnimento a fine job |
| Stirling pdf->text sintetico | 200, testo corretto 30 char | job 3,1 s | 436,1 MiB | pdftotext istantaneo corretto; MarkItDown PDF fallisce (extra assente) |

Outcome tecnico onesto: nessun beneficio dimostrato ancora.
Crawl4AI locale costa ~510-536 MiB PSS e 880 MB disco contro Firecrawl
hosted gratuito equivalente su pagina semplice: valore da provare solo
su pagine JS complesse dove Firecrawl/Playwright falliscono.
Stirling funziona ma boot 33 s lo rende batch occasionale, non
interattivo; valore su pipeline/redazione/conversioni, non pdf->text
semplice (pdftotext vince). Browser Use non eseguibile in sicurezza
finche' il codice scritto dal modello non gira in sandbox dimostrata
(home/segreti inaccessibili, egress allowlist, profilo effimero).

## Gate e guard (src/fangbridge/external_tools_shadow.py)

- Data-class: Browser Use/Crawl4AI solo PUBLIC pubblicabile;
  Stirling PUBLIC/INTERNAL locale; SECRET mai.
- URL: solo https pubblica, no credenziali/IP privati/porte strane
  (SSRF); loopback solo `--allow-local` sintetico.
- Browser Use: status/plan/probe; `run` sempre blocked
  `sandbox_unproven`, anche con `--operator-ok`. Mai cloud browser,
  CAPTCHA, proxy residenziali, login/cookie operator, chiave cloud.
- Crawl4AI: una pagina alla volta, Chrome di sistema, nessuna chiave
  LLM, nessun server Docker/MCP, niente stealth/proxy/deep-crawl.
  Telemetria off via env, output cappato, timeout, PSS misurato.
- Stirling: job singolo `run <file.pdf> --data-class internal`,
  server.jar solo 127.0.0.1 porta 18087, heap 768m, file max 50 MB
  header PDF, spegnimento TERM/KILL sempre. OCR non provato:
  tesseract/ocrmypdf assenti su local-host, dichiarato.
- Env figlio senza KEY/TOKEN/SECRET/PASSWORD; argv senza shell.

Comandi:
`scripts/fang-browser-use-shadow status|plan|probe|run`
`scripts/fang-crawl4ai-shadow fetch <url-https-publica>`
`scripts/fang-stirling-pdf-shadow status|run <file.pdf> --data-class internal`

## Registro e rollback

Catalogo/componenti/passport: tre entry shadow. REGISTRO-SCARTI:
Dify/Open WebUI/OpenHands/Maxun/Coolify/Supabase self-host scartati
su local-host, Langflow observe (doc244).
Rollback: rimuovi entry catalogo/componente/passport e wrapper;
venv/jar isolati in `~/.local/share/fangbridge/p1/` cancellabili;
core-lite/default invariati in ogni caso.

## Prossimi outcome (nessuna promozione ora)

1. Crawl4AI vs Firecrawl/Playwright su 10 URL PUBLIC JS complessi:
   completezza markdown/token/latenza/PSS.
2. Stirling vs tool locali su 5 PDF sintetici/pubblici per
   redazione/compressione/conversione (non solo testo).
3. Browser Use: prima sandbox dimostrata, poi 10 task PUBLIC
   read-only contro Playwright con modello free PUBLIC e cap token.
Promozione solo cella con beneficio >=10%, zero critici, gate operator.
