# Fase236 — Shell MCP system (credentials/autonomous/shell) + lotto3 test

Data: 2026-12-28. Piano212/219 residui, ordine raccomandato Fase221:
credentials/autonomous/shell prima di hands/ssh/apt.

## Hardening

- `fangbridge_credentials.py`: AES-256-GCM fail-closed (rimosso fallback
  Fernet rotto: salt non salvato, decrypt assumeva formato AES); formato
  `fb1:<iterazioni>:base64(salt+nonce+ct)`, PBKDF2 600k per nuovi store,
  legacy 100k ancora leggibile; master hash verificato con
  `hmac.compare_digest` (nuovo+legacy); scritture atomiche owner-only
  600 (`credentials.enc`, `.master_hash`), temp stesso dir + `os.replace`.
  Valori mai in output/log; modulo resta system/secret_local_only, gate
  operator esplicito, mai live/default.
- `fangbridge_autonomous_executor.py`: bare `except:` sostituito da
  eccezioni tipizzate JSON/struttura; risultati scritti atomici 600.
  Tentacoli restano allowlist fissa, argv senza shell, timeout dichiarato.
- `fangbridge_shell.py`: rimosso unico `shell=True` (pipeline
  `free|grep|awk`) sostituito da lettura `/proc/meminfo` stdlib.

## Lotto3 test CI

Aggiunti a gate+coverage CI (verificati hermetici su local-host, 28 passed con
Fase236): `test_breaker_states`, `test_compaction`, `test_concurrent`,
`test_autonomy` + `test_fase236_shell_mcp_system`. Manifest rigenerato
con `batch3_behavior`; conteggi da `config/ci-test-manifest.json`.

## Residui / scelte operator

- Prossimi moduli system: hands/ssh/apt/dbus/chrome (shell/sudo residui
  ratchet Fase221), poi lotto4 test.
- Sync pubblico Fasi233-236: candidato curato da costruire/approvare,
  nessuna pubblicazione senza ok esplicito (provider docs contengono
  limiti/quote: pubblicare aggregati o trim = scelta operator).
- Munito/Regolo key ancora mancanti (registrazione operator).
