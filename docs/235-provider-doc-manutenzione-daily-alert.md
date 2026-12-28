# Fase235 — Documento provider tenuto aggiornato: manutenzione daily + alert (2026-12-28)

Necessità operator: il documento provider (doc234, tabella completa
attivi/shadow/opt-in/mancano-key/scartati) deve restare aggiornato su
scadenze, integrazioni e cambiamenti, senza dipendere dalla memoria.

## Meccanismo

- Config: `config/provider-doc-maintenance.toml` — sorgenti fingerprint,
  scadenze dichiarate (Inferway pack 20M scade 2027-01-25, alert
  30/14/7/1 giorni), chiavi attese per nome (Munito/Regolo mancanti,
  Baseten presente), unknown da confermare (saldo Baseten, quota
  AXLE/Wolfram, Manus credit_usage).
- Modulo: `src/fangbridge/provider_doc_maintenance.py`; CLI
  `scripts/fang-provider-doc check|status|update [--apply] [--strict]`.
- Integrazione: passo `provider-doc-fase235` nella manutenzione daily
  esistente 04:30 (`scripts/fang-manutenzione-daily`), nessun nuovo
  timer/daemon, zero rete, zero token, chiavi API rimosse dall'ambiente
  come per gli altri passi; presenza chiavi solo per nome dalla fonte
  segreti, valori mai in output/stato/log/documento.
- Stato fuori repo `~/.local/state/fangbridge/provider-doc-maintenance.json`
  (dir 700, file 600): fingerprint sorgenti, alert visti con cooldown
  7 giorni (critici sempre riemessi), scadenze, chiavi, stale.

## Cosa rileva

1. Scadenze: bucket `<=30d/<=14d/<=7d/<=1d/expired`; Regolo trial dallo
   stato onboarding (not_started/alert/expired, mai auto-paid).
2. Integrazioni/cambiamenti: fingerprint SHA-256 di free-pool, catalogo,
   component-state, passport, manus/math config, registro scarti e
   config stessa; se cambiano dall'ultimo check, alert
   `doc-sources-changed` = tabelle doc234 da rivedere con evidenza.
3. Passport TTL scaduti/in scadenza (provider free/trial TTL 7 giorni:
   riprobe zero-pay) e `verified_on` free-pool oltre 45 giorni
   (limiti/modelli da riverificare su fonti ufficiali).
4. Chiavi mancanti per nome e unknown dichiarati (saldo/quota).

## Documento aggiornato senza sporcare il repo

La manutenzione aggiorna solo il blocco generato in doc234
(`provider-doc-maintenance:begin/end`) e solo quando cambia qualcosa di
materiale: bucket scadenza, stato trial, chiavi, conteggi stale,
fingerprint sorgenti, alert attivi. Il countdown giornaliero vive in
stato/log, non nel documento: niente diff quotidiano. Le tabelle
semantiche (limiti/modelli/motivi scarto) non vengono riscritte in
automatico: l'alert chiede revisione operator/Muse con evidenza, poi
commit/push privato come ogni fase.

## Alert e gate

Alert nel log manutenzione daily (`alerts_new` con id/severità,
`alerts_repeated` deduplicati) e nello stato 600. Nessuna azione
automatica: niente registrazioni, spesa, top-up, auto-paid, promozione
shadow. Scadenza trial/pack = stop/uso pianificato solo con gate operator.

Test: `tests/test_fase235_provider_doc_maintenance.py` in entrambe le
liste CI; manifest rigenerato.
