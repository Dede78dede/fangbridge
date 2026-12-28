# Fase250 — Monty sandbox BrowserUse + reverse skill quarantena

## Monty
- pydantic-monty 1.7.0 MIT, venv isolato fuori repo
  `~/.local/share/fangbridge/p1/monty-1.7.0` (~60MB), nessun residente.
- Interprete Python subset in Rust: nel sandbox niente FS/rete/env/
  processi; uscita solo host functions esplicite. Qui una sola opzionale:
  `fetch_text(url)` PUBLIC https validata anti-SSRF, cap 5 fetch/200KB/
  8000 char. Nessun mount, classe host, login/cookie/form/click.
- `scripts/fang-monty-shadow status|plan|probe|run --operator-ok [--browser]`
  code da stdin, cap 20k char, timeout <=30s, memoria <=256MB, env figlio
  senza segreti, PSS misurato. SECRET mai; browser solo PUBLIC.
- Browser Use diretto resta **bloccato**: il suo Python CPython con import
  browser_use non gira in Monty; Monty e' l'alternativa code-mode governata
  (il modello orchestra fetch tipizzate, non esegue codice host libero).
- Probe escape verificata su local-host: open/os.environ/socket/subprocess/
  pathlib bloccati, compute OK, timeout loop OK. Shadow, promozione solo
  >=10 coppie beneficio>=10% zero critici gate operator. Fallback Playwright/
  Firecrawl/Crawl4AI. Limite: subset Python, niente numpy/pacchetti terzi;
  host function = autorita' host, percio' allowlist minima tipizzata.

## Reverse skill quarantena
- `config/reverse-skill-quarantine.json`: stato blocked, installed=false.
  reverse-api-engineer/mitmproxy2swagger/mitmproxy-mcp/apiscope/private
  harness registrati con verdetti doc248; nessuna installazione/cattura.
- Gate: autorizzazione/ToS, profilo isolato, HAR 600 fuori repo TTL,
  redazione locale prima LLM, SECRET mai free/web/modello, client audit
  read-only, attivazione per-item operator.
