# 74 — Fase 54 search/STT wrapper Tavily + Groq Whisper

Aggiornato: 2026-12-22 ~22:05 CET. Micro docs: sola documentazione, nessun commit.

## Oggetto

Wrapper unico per due capability di ricerca/trascrizione su provider già
esistenti, in classe pubblica `SearchSTT`, fail-closed per costruzione:
- **search** → Tavily (`TAVILY_API_KEY`)
- **STT** → Groq Whisper (`GROQ_API_KEY`)

Scope micro: solo wrapper + test offline. Nessuno smoke live, nessuna
registrazione account/key, nessun wiring runtime, nessun commit.

## Architettura

- `src/fangbridge/search_stt.py`:
  - classe `SearchSTT` (pubblica)
  - dataclass `SearchResult` / `TranscriptionResult`
  - errori tipizzati: `BridgeError` (base), `MissingCredentialError`,
    `TransportError`
- Trasporto: `urllib` stdlib (`urllib.request.urlopen`), nessuna dipendenza
  nuova (no httpx/requests).

## Fail-closed (invarianti)

- Chiave per NOME: `TAVILY_API_KEY` / `GROQ_API_KEY`, lette dall'ambiente;
  mai loggate, mai restituite, audit per nome e mai per valore.
- Chiave mancante → `MissingCredentialError` PRIMA di qualsiasi chiamata
  rete (nessuna richiesta senza credenziale, fail-closed).
- Timeout esplicito su ogni chiamata rete; errore trasporto → `TransportError`.
- Sanitizzazione dell'input prima della richiesta.
- Nessuna credenziale hardcoded; nessuna nuova registrazione.

## Test

- `tests/test_fase54_search_stt.py`: mock offline di `urllib.request.urlopen`,
  nessuna rete reale, deterministico.
- Esito verificato (venv `~/venvs/fangbridge`, Python 3.14.4):
  - pytest: **10 passed**
  - ruff check (2 file): All checks passed
  - mypy (2 file, `MYPYPATH=src`): Success, no issues

## Smoke live

**NON eseguito.** Nessuna registrazione account/key da validare in questa
fase; il micro è solo wrapper+test. Qualsiasi smoke live resta subordinato
a registrazione/gate operator.

## Gate Exa e Deepgram

- **Exa search**: non adottata. Tavily è il search primario e sufficiente;
  Exa è inutile finché Tavily copre il caso d'uso. Resta fallback solo se
  Tavily si dimostra insufficiente → registrazione gate operator.
- **Deepgram STT**: non adottato. Groq Whisper è lo STT primario e
  sufficiente; Deepgram entra solo se Groq Whisper risulta insufficiente
  (qualità/lingue/quote) → registrazione gate operator.

## Registrazioni (gate operator)

Nessuna nuova registrazione account/key eseguita. Eventuali registrazioni
Exa/Deepgram (o qualsiasi provider aggiuntivo) restano gate operator:
free, no carta, EU/Italia verificati, audit per nome.

## File (repo, commit pendente, nessun push)

- `src/fangbridge/search_stt.py`
- `tests/test_fase54_search_stt.py`
- `docs/74-fase54-search-stt.md` (questo)

## Prossimo

- Decisione operator: integrazione/wiring o commit locale (nessun push).
- Poi Fase 55 (low-RAM pack benchmark) e Fase 56 (sandbox/monitoring).
