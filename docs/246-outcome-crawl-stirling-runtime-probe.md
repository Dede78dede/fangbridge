# Fase246 — Outcome Crawl4AI/Stirling + Runtime API probe read-only

Data: 2026-12-28. Zero token modello, nessuna promozione, key provider
in fondo alla lista lavori (gate operator, una alla volta).

## Crawl4AI vs Firecrawl — 10 coppie PUBLIC reali

Rubric pre-registrata in `external_outcome.py`: success 0.5 + keyword
attesa 0.3 + markdown>=500 char 0.2. Dataset: example.com, Wikipedia
Kaprekar/Golden ratio, MDN JavaScript, python.org, Hacker News,
docs.python asyncio, RFC9110, arXiv Attention, W3C HTML52.

- Successi: Firecrawl 6/10, Crawl4AI 10/10.
- Qualita' mediana: control 0.85, treatment 1.0.
- Latenza mediana: control 2.083 ms, treatment 7.754 ms (3,7x).
- PSS treatment mediana 550,9 MiB; control hosted zero RAM locale.
- Caveat onesti: 4 fallimenti Firecrawl hosted (capacita'/rate, non
  dimostrata causa singola); markdown Crawl4AI molto piu' lungo
  (nav/boilerplate, fino a ~805k char RFC) = costo contesto a valle,
  la rubric char>=500 lo premia senza misurare pulizia.
- Verdetto: **nessuna promozione** (regressione latenza/RAM, pulizia
  non dimostrata). Crawl4AI resta shadow per pagine JS dove Firecrawl
  fallisce; Firecrawl resta primo tentativo PUBLIC.
- Ledger unico: experiment `fase246-crawl4ai-vs-firecrawl`, 20 righe.

## Stirling PDF vs pdftotext — 5 coppie INTERNAL sintetiche

- Qualita' 1.0 entrambi, successi 5/5 entrambi, critici 0.
- Latenza mediana: pdftotext 30 ms, Stirling 36.481 ms
  (boot ~33,4 s + job ~3,0 s per job on-demand).
- PSS Stirling mediana 413,3 MiB.
- Verdetto: **nessuna promozione** per pdf->text semplice; pdftotext
  vince. Stirling resta shadow per operazioni che pdftotext non fa
  (redazione/merge/convert, OCR quando tesseract presente).
- Ledger unico: experiment `fase246-stirling-vs-pdftotext`, 10 righe.

## Runtime API CodeWhale — probe read-only

`scripts/fang-external-outcome runtime`: avvia `codewhale app-server
--http` loopback 127.0.0.1:17878 permission-mode plan, token effimero
solo env (mai argv/log/report), solo GET allowlist, spegnimento sempre.

- `GET /health` noauth/auth: 200, chiavi mode/service/status.
- `GET /v1/usage` noauth: 401; auth: 200, chiavi
  buckets/group_by/since/totals/until (valori aggregati non riportati).
- Server fermato verificato. Nessuna sessione/turno/approvazione letta
  o comandata: drive/approvals = gate separato operator.
- Uso futuro possibile: WebUI read-only puo' leggere usage via questo
  probe invece di stimare; token = autorita' piena, mai esposto.

## Gate e prossimi passi

- Browser Use run resta bloccato (sandbox non dimostrata).
- Promozioni solo per cella: >=10 coppie, beneficio>=10%,
  qualita'/latenza/turni senza regressioni, zero critici, ok operator.
- Key in fondo lista: Regolo (rate-limit login, riprovare domani),
  FreeInference, Zhipu, Merkium, Raon, OpenTyphoon, Plugsky,
  Mixlayer, Agnes, NovAI — una alla volta, file 600, stop se carta.
