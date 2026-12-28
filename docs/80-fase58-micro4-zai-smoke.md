# 80 — Fase 58 micro4: rimozione zai-flash + smoke live search/STT

Data: 2026-12-23. Esecutore engineering (CodeWhale). Scope micro: config
free-pool + wrapper search/STT + test + doc. Nessun commit/push, pinning
NON toccato, nessuna registrazione (no ledger/registro).

## 1) zai-flash rimosso

- `config/free-pool.toml`: eliminato il blocco `[providers.zai-flash]` e la
  voce `"zai-flash"` dall'alias `public-second-opinion` (ora
  `["ovh-anon-120b", "openrouter-free"]`). Provider: 8 → 7. Nessun altro
  provider toccato.
- `tests/test_free_pool.py`: allineato il test config reale (enabled=true,
  providers=7, alias senza zai-flash, nessun provider con `ZAI_API_KEY`).
- Verifica: `grep zai-flash` ora colpisce solo docs storici/registro
  (`docs/70`, `docs/77`, `docs/REGISTRO-SCARTI.md`), non config/codice/test.

## 2) Smoke live (wrapper `src/fangbridge/search_stt.py`)

Chiavi caricate per NOME da `~/.config/fangbridge/secrets.env` nel processo,
mai stampate. Audio WAV generato stdlib (seno 440 Hz, 1.5 s, 16 kHz mono).

| check | esito | latenza | dettaglio |
|-------|-------|---------|-----------|
| Tavily search "meteo Roma oggi" | 401 | ~0.25–5.5 s | chiave rifiutata (dead), 0 risultati |
| Groq Whisper (tone.wav) | 200 | ~440 ms | text=`"."` (tono sintetico, non voce) |

Nota wrapper: il primo run Groq falliva con Cloudflare error 1010 (403) —
l'UA di default di urllib è respinto, stesso problema già documentato in
`free_pool/pool.py`. Aggiunto `_USER_AGENT = "curl/8.5.0"` in `_post_json`
(+ assert nel test Fase 54). Dopo il fix Groq Whisper risponde 200.

- Tavily: chiave `TAVILY_API_KEY` in secrets.env non più valida (401
  "invalid API key") — issue credenziale esterna, fuori scope micro.
- Groq: pipeline STT OK; il testo è vuoto/punteggiatura perché l'audio è un
  tono sintetico, non parlato (nessuna TTS in stdlib).

## 3) Verifica

- pytest (venv `/home/user/venvs/fangbridge`): subset
  free_pool + fase54 + fase58 = **45 passed, 1 skipped** (smoke free-pool
  opt-in off, fuori CI).
- ruff sui file toccati (`src/fangbridge/search_stt.py`,
  `tests/test_fase54_search_stt.py`, `tests/test_free_pool.py`): pulito.

## Limiti epistemici

- Tavily non verificato live per colpa della chiave scaduta: il wrapper è
  esercitato solo a livello trasporto (401 → `TransportError`), non fino a
  una risposta `200` con risultati.
- Groq verificato end-to-end ma con tono sintetico: nessuna trascrizione
  parlata reale (atteso, non una regressione).
