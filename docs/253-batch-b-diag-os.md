# Fase253 — Batch B diag/os hardening

Data: 2026-12-29. Autorizzazione operator: sequenza Batch B diag/os
system residui. Nessun modulo diventa live/default; core-lite
invariato; catalogo invariato (fangbridge-os e fangbridge-diag gia
active, nessun nuovo componente).

## Hardening

- `fangbridge_os.py`: zero shell, argv fissi ovunque. Nome unit
  validato (`^[A-Za-z0-9][A-Za-z0-9_@.:-]*$`, niente `..`/opzioni);
  `restart` solo user unit `fangbridge-*` (`.service` opzionale,
  `.timer` e unit di sistema rifiutate), `status`/journal read-only
  su unit valide. Limiti clampati (events 1-100, journal 1-200;
  input non intero o stringa non numerica -> default, mai in argv).
  `notify`: icona validata, urgency in allowlist, titolo/body dopo
  `--` (non possono diventare opzioni), bus dalla uid reale.
  Network/events/history/DNS da letture dirette di file fissi e
  parsing in Python (niente pipe awk/grep/tail). Backup: script
  fisso con interprete corrente, timeout 60s, esito dal returncode.
  UFW/AppArmor: eseguiti senza privilegi, nessuna escalation e
  nessuna password incorporata; se il tool richiede root lo
  dichiara. Tipi completi, rimosso `mypy: ignore-errors`.
- `fangbridge_diag.py`: zero shell; i tool non prendono argomenti,
  quindi nessun input chiamante raggiunge una riga di comando.
  Probe a argv fissi (ping/ip/systemctl/uptime/sensors) o letture
  dirette (`/proc/meminfo`, `/proc/loadavg`, `/etc/resolv.conf`,
  catalogo MCP contato senza leggere valori in output). Ping
  esterno eseguito una volta sola. Suggerimenti senza escalation:
  riavvio NetworkManager solo con gate operatore. Tipi completi,
  rimosso `mypy: ignore-errors`. Segnale `network` ora dichiarato
  (ping/socket): privilegi `subprocess+network_egress`, accurato.
- `fangbridge_mcp_diag.py`: solo metadati, mai body di
  request/response; import senza side effect su filesystem;
  directory log lazy 700, file giornaliero 600; stringhe ripulite
  da caratteri di controllo e clampate, latency clampata, righe
  malformate saltate con eccezioni tipizzate (bare except rimosso),
  summary sulle ultime 10000 righe.

## Governance

- `fangbridge_diag` resta `system` per stem esatto in
  `scripts/fang-mcp-risk-map` (`SYSTEM_STEMS`): diagnostica di
  sistema/rete/servizi con dati internal; rimuovere shell/sudo non
  deve abbassare il gate come effetto collaterale.
- Baseline ratchet abbassate ai valori misurati, mai alzate.

## Conteggi prima/dopo

| Misura | Prima | Dopo |
|---|---:|---:|
| Moduli shell_true | 30 | 28 |
| Moduli sudo | 9 | 7 |
| Ruff S602 globale | 95 | 93 |
| Ruff S602 system | 39 | 37 |
| Ruff E722 globale | 181 | 180 |
| Ruff E722 system | 41 | 41 |
| Mypy system errori/file | 200/16 | 200/16 |
| Moduli system | 27 | 27 |
| catalog_status null | 85/202 | 85/202 |
| Catalogo/componenti | 121/101 | 121/101 |
| Test manifest/in CI | 379/158 | 380/159 |

Test negativi injection in
`tests/test_fase253_batch_b_diag_os.py` (gate+coverage CI):
service/limit/icon/urgency ostili rifiutati senza subprocess,
restart fuori allowlist rifiutato, argv e assenza di shell
verificati, log metadati-only con modi 700/600.
Residui: Batch C android, D sentinel/code_agent.
