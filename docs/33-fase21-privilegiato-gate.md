# Fase 21 — Categoria D privilegiato con gate — 2026-12-21

operator approvato senza push. Full mode agenti attivo, gate L1, segreti least-privilege.

## Test tool reali sicuri

16 server D, env senza segreti, timeout, nessun sms/payment/transfer reale, scrittura solo sandbox/temp dove applicabile.

Promossi 13/16 dopo tool reale read-only/sandbox:
claw-ssh (ssh_health 127.0.0.1), fangbridge-apt (apt_list), fangbridge-chrome-manager (chrome_status), fangbridge-db (db_status), fangbridge-dbus-bridge (dbus_property get), fangbridge-engram-sync (daily_digest), fangbridge-google (drive_list), fangbridge-pr-automation (pr_list), fangbridge-ssh-remote (ssh_ls /tmp), fangbridge-telegram-gateway (telegram_poll), fangbridge_auth (auth_verify token invalido), fangbridge_memory_sync (sync_status), google_cloud (google_drive_list).

Non promossi, in REGISTRO-SCARTI:
- fangbridge-writer: code_jules_status richiede JULES_API_KEY, non verificato senza segreti.
- github-backup: unico tool backup_config scrive su GitHub, nessun test read-only sicuro.
- telegram_bot: telegram_status internal error; duplicato del gateway promosso.

## Configurazioni reali

Backup `~/backups-fangbridge/fase21-20261221-183209/`.
- Profilo `privilegiato`: 3 esistenti + 13 promossi = 16, contratto 16/16 pass.
- Profilo `sperimentale`: promossi rimossi, 71 restanti.
- Catalogo: promossi active/profilo privilegiato con esito tool reale; non promossi con esito fail.
- Meta-router `fang_propose`: trigger D (ssh/apt/chrome/db/dbus/google/pr/telegram/auth/sync) → profilo privilegiato, sequenza read-only-first, `approval_required=true`; trigger A/B invariati approval false. Metriche proposte JSONL esistenti.
- Gate L1 esteso ask: send/install/merge/write/upload/backup/create oltre a delete/remove/kill/shell/exec/transfer/payment. Verificato payload: telegram_send ask, pr_merge ask, apt_install ask, db_status allow, wipe deny; audit JSONL L1 registrato.
- Doctor CodeWhale pulito.

## Git

Commit locale, scan segreti, nessun push. Avanti su origin dopo commit: 4.
