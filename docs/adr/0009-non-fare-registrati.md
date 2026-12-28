# 0009 — Non-fare registrati (chiusura formale)

- Stato: Accettato
- Data: 2026-12-22
- Origine: roadmap report 51 §4 e decisione 4, approvata da operator

## Contesto

Sprint e proposte storici (async totale, structlog totale,
SLSA2/sigstore, FIPS, migrazione Rust) restavano aperti sulla
carta e venivano riproposti a ogni revisione, consumando contesto
senza nuova evidenza.

## Decisione

Chiusi come **non fare / sostituiti**, riapribili solo con nuova
evidenza e nuovo ADR:

- migrazione Rust totale del progetto (prototipo D1 escluso, ADR 0006);
- FIPS 140-3: valida moduli crittografici via CMVP, non
  auto-certificabile, fuori scope per progetto personale privato;
- SLSA 2/3 e sigstore/Rekor pubblico su repo privato (ADR 0010);
- PyPI/wheel pubblico: repo privato, tag interni;
- consolidamento async fondendo processi MCP (isolamento ADR-0002);
- structlog big-bang; mypy strict globale; coverage feticcio su
  server esclusi;
- wrapper HTTP gateway senza client concreto (solo Streamable
  HTTP localhost con Origin check e auth, se emerge un client);
- WebUI/OpenFang/consciousness auto-avviati senza evidenza;
- nuovi runtime agente (DSH come runtime, DSHBox): DSH resta
  riferimento/plugin selettivi;
- motori KG/RAG vettoriali pesanti su local-host; SLM locale come
  cervello CodeWhale;
- ono-sendai TUI finche' Promptfoo non lascia gap (ADR 0008).

## Conseguenze

Le revisioni future partono da questi confini invece di
ridiscuterli. REGISTRO-SCARTI resta il dettaglio operativo con
condizioni di riattivazione per voce.

## Conferma / riapertura

Revisione registro scarti Fase 48 con operator. Ogni riapertura
richiede evidenza nuova (misura, caso d'uso, vincolo esterno) e
ADR che supersede la voce interessata.
