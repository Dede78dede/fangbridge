# Fase240 — System hands/ssh/apt hardening + lotto4 test CI

Data: 2026-12-28. Residuo piano212/219 dopo Fase236
(credentials/autonomous/shell): hands/ssh/apt, revisione reale per
modulo, niente sed cieco. Moduli restano system, gate operator esplicito,
mai live/default; nessuna promozione shadow, zero-pay.

## APT (`fangbridge_apt.py`, il peggiore)

Prima: `_run(cmd: str)` con `sudo -n {cmd}` e
`echo '{PASS}' | sudo -S {cmd}` in `shell=True` (password in argv della
shell, injection via `packages`), `sudo_unlock` con echo password in
shell e salvataggio prima della verifica, `apt_list` dpkg in shell con
filter utente non validato.

Ora: argv-only ovunque (zero `shell=True` nel modulo), password solo
via stdin (`input=`) a `sudo -S -p ''`, mai in argv/shell/log;
allowlist esatta comandi sudo (`apt-get install/remove -y`,
`update -qq`, `upgrade -s -y`, `snap refresh`, argomenti extra
rifiutati); nomi pacchetto validati regex Debian
(`^[a-z0-9][a-z0-9+.-]{1,}(:arch)?$`, max 50, niente opzioni/shell
metachars); `apt_search`/`apt_list` argv con query/filter validati
(`dpkg -l -- <filter>`, parsing `ii` in Python); `sudo_unlock`
verifica via stdin prima di persistere, scrittura atomica 600
(password errata mai salvata); timeout clamp 1-600s.

## Hands (`fangbridge_hands.py`, `fangbridge_hands_unified.py`)

- `free|grep|awk` (2 in hands, 1 in unified) sostituiti da lettura
  `/proc/meminfo` stdlib; `df|tail|awk` da `shutil.disk_usage`;
  `curl localhost:11434` da `urllib` localhost.
- `systemctl --user is-active {n}.service` f-string shell sostituito
  da argv `systemctl --user is-active -- <unit>` con nome servizio
  validato regex (injection rifiutata senza subprocess).
- Bare `except:` eliminati in entrambi: eccezioni tipizzate
  (rete/JSON/struttura/OSError) dove sensato.

## SSH (`claw_ssh.py`, `fangbridge_ssh_remote.py`)

Già argv, ma con difetti dimostrati, corretti:
- `StrictHostKeyChecking=no` in entrambi -> `accept-new` (TOFU:
  prima chiave accettata, chiave cambiata rifiutata) + `BatchMode=yes`.
- `claw_ssh`: host validato regex (rifiuta option-injection tipo
  `-oProxyCommand=...`), path scp validati (niente leading `-`/newline).
- `fangbridge_ssh_remote`: argomenti remoti di read/write/grep/ls/rm
  ora `shlex.quote` + `--` dove supportato (prima path/pattern
  interpolati grezzi nella shell remota; `ssh_bash` resta shell
  dichiarata del tool), env `SSH_HOST/SSH_USER/SSH_PORT` validati,
  timeout clamp 1-300s, `SSH_KEY` finalmente usato (`-i` +
  `IdentitiesOnly=yes`) se il file esiste.

## Ratchet risk-map (scende solo)

- `shell_true_modules` 36 -> 33; ruff E722 203 -> 181, S602 122 -> 111;
  system (27 moduli) E722 63 -> 41, S602 66 -> 55.
- Baseline in `scripts/fang-mcp-risk-map` + `config/mcp-risk-map.json`
  abbassate ai nuovi conteggi (181/111, system 41/55), mai alzate.
- mypy apt+hands_unified (annotati in questa fase): Success,
  `--follow-imports=skip`; hands/claw/ssh_remote restano
  `# mypy: ignore-errors` preesistente dichiarato.

## Lotto4 test CI

14 file behavior hermetici verdi su local-host aggiunti a gate+coverage via
`BATCH4` in `scripts/fang-ci-manifest` (check ora esige lotto3+4 in
gate+coverage): crud, debate/distillation pattern, error_handling,
free_pool_contract, logging, plugin_manager, scheduler,
semantic_cache, embedding, numerical, mixture_pattern,
patterns_mock, shadow_embed. Path hardcoded `~/.deepseek/src`
corretti a relativi in 7 file. In coverage anche
`test_fase239_munito_live` (prima solo gate) e nuovo
`test_fase240_hands_ssh_apt` (injection pacchetto/servizio/host/path
rifiutata, password non in argv con mock subprocess).
Manifest: total 370 -> 371, in_ci_any 135 -> 150, gate 94 -> 109,
coverage 124 -> 140, fuori CI 235 -> 221. Coverage `fail_under` 19,5
invariato.
Esclusi dal lotto con failure reali dichiarati (non corretti fuori
scope): async_memory/memory_chunking/memory_edge/memory_deep
(sqlite thread) e mcp_adapter (handler_error).

## Outcome / ledger unico (verifica, nessun outcome inventato)

Ledger unico: 287 eventi (outcome 161, budget 59, executor 32,
embed 18, provider 16, passport_probe 1), mode shadow, zero-pay.
Celle promosse: PUBLIC evidence+skeleton (eligible/promoted,
evidence 10 coppie, beneficio mediano 33,6%) e INTERNAL complex
discovery (promoted eccezione operator, eligible false, evidence 10
coppie, beneficio token mediano 80,9%); run reali Fase227 5+5,
qualità 1,0, critici 0. Nessuna nuova promozione, nessun outcome
registrato in questa fase.

## Residui / scelte operator

- Prossimi moduli system: dbus/chrome/android (shell/sudo residui
  ratchet), poi lotto5 test; failure memory/sqlite-thread da
  affrontare come fase dedicata se operator vuole.
- Sync pubblico fasi238-240: candidato curato preparato in locale,
  nessuna pubblicazione senza ok esplicito (pubblica così / trim docs
  provider = scelta operator).
- Key provider (Regolo ecc.) in fondo lista: nessuna registrazione,
  nessuna key chiesta in questa fase.
