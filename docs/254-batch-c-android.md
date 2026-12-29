# Fase254 — Batch C android hardening

Data: 2026-12-29. Autorizzazione operator: sequenza Batch C android
system residui. Nessun modulo diventa live/default; core-lite
invariato; catalogo invariato (fangbridge-android gia active nel
profilo telefono opt-in, nessun nuovo componente).

## Hardening

- `fangbridge_android.py`: rimossa la shell remota nascosta.
  Il tool `android_shell` non esiste piu (24 -> 23 tool) e
  `cmd.split()` e sparito: ogni comando esterno e un argv fisso.
  `adb shell` e usato solo con sottocomandi fissi piu token
  validati (coordinate intere clampate 0-10000, durata swipe
  1-10000, testo con charset dichiarato `[A-Za-z0-9 .,_@+-]`),
  perche adb unisce gli argomenti per la shell del device:
  metacaratteri rifiutati prima di qualsiasi subprocess. Testo
  libero va via KDE Connect come singolo argv `--option=value`,
  mai interpolato in una shell locale o remota.
- Device validati: seriale ADB / id KDE Connect con regex senza
  metacaratteri, slash o dash iniziale; scelta esplicita opzionale
  (`device`) verificata contro i device pronti, un solo device
  pronto usato in automatico, piu device senza scelta = errore
  fail-closed (niente tap/backup sul telefono sbagliato). Cache
  KDE Connect rimossa.
- Filtri/path: filtro package applicato in Python sul risultato
  di `pm list packages` fisso (niente pipe remota), package
  restituiti validati; backup solo da `/sdcard/...` o
  `/storage/emulated/0/...` senza traversal/metacaratteri,
  destinazione `~/PhoneBackup/<ts>` 0700 con controllo symlink/
  contenimento, esito rc/errore in status; share solo URL
  http(s) senza credenziali, file regolari non sensibili sotto
  home (`.ssh`/segreti rifiutati) o testo; destinazione SMS,
  command id e MAC Bluetooth validati; screenshot binario
  `exec-out` con magic PNG, cap 20 MiB, file 0600 in directory
  0700; scrcpy con seriale validato, processo detached.
- Syncthing: chiave solo da env o fonte segreti protetta
  (file regolare, non symlink, proprietario = utente effettivo,
  modo owner-only, cap dimensione), processo-only, mai loggata
  ne restituita al modello; assente o fonte non owner-only =
  REST saltato fail-closed con fallback CLI dichiarato
  (`rest: skipped_no_api_key` / `unavailable`, `fallback: cli`).
  REST solo loopback `127.0.0.1:8384`, campi status in allowlist.
- `automations/adb-sync.sh` (privato): niente stringhe
  `adb shell "..."`, comandi a token fissi con seriale validato
  e un solo device pronto, directory remote in allowlist, nomi
  file dal telefono validati come basename senza traversal
  prima di `adb pull`.
- Tipi completi nel modulo android: errori mypy del file 34 -> 0.

## Governance

- `fangbridge_android` resta `system` (stem android), gate
  invariato: rimuovere la shell remota non abbassa il gate come
  effetto collaterale.
- Baseline ratchet abbassata ai valori misurati, mai alzata:
  mypy system 200/16 -> 166/15. Shell_true/sudo/ruff invariati
  perche il modulo non aveva segnali testuali: la shell era
  remota nascosta, ora rimossa e coperta da test negativi.

## Conteggi prima/dopo

| Misura | Prima | Dopo |
|---|---:|---:|
| Tool android | 24 | 23 |
| Moduli shell_true | 28 | 28 |
| Moduli sudo | 7 | 7 |
| Ruff S602 globale | 93 | 93 |
| Ruff S602 system | 37 | 37 |
| Ruff E722 globale | 180 | 180 |
| Ruff E722 system | 41 | 41 |
| Mypy system errori/file | 200/16 | 166/15 |
| Mypy fangbridge_android | 34 | 0 |
| Moduli system | 27 | 27 |
| Catalogo/componenti | 121/101 | 121/101 |
| Test manifest/in CI | 380/159 | 381/160 |

Test negativi injection/path traversal in
`tests/test_fase254_batch_c_android.py` (gate+coverage CI):
coordinate/testo/filtro/device/destinazione/command-id/MAC
ostili rifiutati senza subprocess, argv fissi verificati,
device multipli fail-closed, share traversal/sensibili
rifiutati, backup traversal rifiutato, Syncthing senza chiave
o con fonte non owner-only in fallback CLI dichiarato e chiave
mai restituita, screenshot PNG con modi 0700/0600.
Residui: Batch D sentinel/code_agent, poi WebUI, BrowserUse,
Syncthing, prompt-audit, Kaggle analisi.
