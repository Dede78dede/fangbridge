# Connessioni local-host — script avvio automatico (richiesta operator)

Data: 22 dicembre 2026, notte. Richiesta operator integrata dopo
Fase 47 (commit locale `94978fd`), stessa sequenza singola.
**Nessun push** (checkpoint Fase 45 gia' pushato; push ulteriore
solo con approvazione operator).

## 1. Analisi preliminare (read-only, senza segreti)

- Git pulito a `94978fd`. Tailscale attivo su local-host (peer muse
  online, Xiaomi Pad 7 Pro offline da ~23h). ADB: Redmi Note 11
  Pro 5G presente via USB (`a102baec2a52`, RNDIS+ADB), Xiaomi Pad
  7 Pro assente da ADB (seriale non noto da config: scoperta
  dinamica, nessun seriale inventato). Shizuku fermo, pacchetto
  presente con `lib/arm64/libshizuku.so`.
- Tethering USB gia' attivo: interfaccia `enx*` connessa in
  NetworkManager, rotta default metrica 100, Wi-Fi metrica 600:
  lo script non deve rompere nulla, solo verificare/riconnettere.
- Bluetooth acceso, Pad e Redmi gia' associati (Pad connesso).
  KDE Connect: demone attivo, entrambi associati, Redmi
  raggiungibile. Nessuna unit/icona connessioni preesistente:
  backup preventivo comunque implementato in `--install`.

## 2. Artefatto

`scripts/fang-connessioni` (bash, idempotente, flock, log in
`~/.local/state/fang-connessioni/connessioni.log`):

- Modi: esecuzione ora, `--auto` (avviso desktop + attesa 30s),
  `--status` sola lettura, `--dry-run`, `--install` (backup +
  unit systemd user + icona desktop).
- Passi, fallimenti singoli non fatali e loggati: cavo USB
  (lsusb Xiaomi), Tailscale (verifica, `tailscale up` solo se
  fermo), ADB device autorizzati presenti, Shizuku via ADB
  (`libshizuku.so` dal path pacchetto, verifica pidof),
  tethering USB/NM (solo `nmcli device connect` su `enx*` se
  disconnessa; mai profili creati/cancellati, metriche o rotte
  toccate), Bluetooth (power on se spento, connect solo device
  gia' associati Redmi/Xiaomi), KDE Connect (demone + refresh +
  elenco). Riepilogo + notifica finale.
- Config opzionale fuori repo
  `~/.config/fang-connessioni/config.env`
  (`KNOWN_ADB_SERIALS`, `BT_NAME_MATCH`); nessun segreto/MAC
  hardcoded (scoperta dinamica).
- Autostart: `fang-connessioni.timer` systemd user
  `OnStartupSec=30s` -> service `--auto` avvisa e attende 30s ->
  esecuzione ~1 minuto dopo avvio utente. Icona
  `~/Desktop/Connessioni.desktop` (+ applicazioni) con azioni
  Stato/Dry-run in terminale, per avvio/riavvio manuale.

## 3. Autonomia CodeWhale

- Skill `skills/connessioni-local-host/SKILL.md` (propria, force-add
  dichiarato: `skills/` e' gitignored per le terze archiviate).
- Trigger meta-router: pattern connessioni/tailscale/adb/
  shizuku/tethering/kde connect -> sequenza read-only-first
  `fangbridge-android` (android_devices, bluetooth_list),
  profilo privilegiato categoria D, approval_required.
- Gate L1 (`hooks/tool_call_before_gate.py`): esecuzione
  `fang-connessioni`, `tailscale up/down`, `adb shell/connect`,
  `nmcli ... connect/disconnect`, `bluetoothctl connect/pair`
  e tool MCP tailscale/shizuku/tethering = **ask**;
  `--status`/`--dry-run` = allow. L'autostart systemd non passa
  dal gate (decisione operator registrata qui).

## 4. Verifica (misurata su local-host)

- `--status` e `--dry-run`: nessuna modifica, riepilogo corretto
  (Shizuku da avviare, tethering ok, KDE entrambi associati).
- `--install`: timer enabled, service/icona creati, backup dir
  predisposta (nessun file preesistente da salvare).
- Catena completa reale: start timer -> service `--auto`
  SUCCESS in ~41s (avviso + 30s + passi): Shizuku avviato e
  confermato pidof, tethering gia' connesso, KDE Redmi
  raggiungibile, Bluetooth Pad gia' connesso; connect BT Redmi
  fallito `br-connection-page-timeout` (non fatale, loggato:
  telefono non raggiungibile BT in quel momento).
- Idempotenza: `--status` successivo riporta Shizuku gia' attivo.
- Test `tests/test_connessioni_dede.py`: modi/sicurezza script,
  skill, trigger D, gate ask/allow. Subset CI aggiornato.

Rollback: `systemctl --user disable --now fang-connessioni.timer`,
rimuovere unit/icona (backup in
`~/.local/state/fang-connessioni/backup-*`), revert commit.
Shizuku si ferma al riavvio del telefono.
