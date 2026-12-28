# 72 — Fase 52: osservazione free-pool in delay (preparazione)

Data preparazione: 2026-12-22 (fase NON completata: preparata, T0 pianificato,
nessun run osservato). Fonte criteri: doc85 §3. Registro: 87.

## Stato

- **Fase 52 = AVVIATA/preparata, NON completata.** Nessun run daily free-pool
  ancora osservato; nessuna decisione di merito presa.
- Flag free-pool **`enabled = false`** (config/free-pool.toml): NON attivato.
- Report deterministico pronto: `scripts/fang-fase52-report` (sola lettura,
  test offline `tests/test_fase52_report.py` 6 pass).

## T0 pianificato

- T0 = **primo run daily 04:30 con free-pool attivo**.
- Pianificato (provisionale): **2026-12-23T04:30:00+01:00** (CET), primo 04:30
  successivo alla preparazione. Data reale = primo 04:30 successivo
  all'attivazione del wiring (vedi gate tecnico sotto).
- Finestre in delay (dati chiusi ≥24 h, run del giorno escluso):
  - T0+1  = 2026-12-24 04:30 — smoke tecnico (run partito, ledger scritto,
    zero paid, zero segreti). Nessuna decisione di merito.
  - T0+3  = 2026-12-26 04:30 — prima lettura delay su 3 run; solo correttiva
    (alias/modello), non promozione.
  - T0+7  = 2026-12-30 04:30 — gate intermedio: successo ≥ baseline, outcome
    100%, costi zero dal ledger; sotto soglia → rollback flag off + nuovo T0.
  - T0+14 = 2027-01-06 04:30 — gate finale con operator: promozione / estensione
    / rollback.

## Soglie (doc85 §3, implementate nel report)

1. zero chiamate paid (status 402 / `error_kind` payment_required|paid);
2. zero segreti (nessuna riga `error_kind=secret_blocked`; `data_class=secret`
   già vietata dallo schema CHECK del ledger);
3. outcome registrati 100% (nessuna riga `outcome=unknown` in finestra);
4. successo ≥ baseline (alias `maintenance`: success/unused vs error/quality;
   `skipped` neutro e loggato; baseline = 1.0 = 10 ok / 0 errori pre-free-pool);
5. 429 assorbiti da breaker senza retry in loop (nessuna chiamata allo stesso
   provider entro il cooldown 900 s da un 429);
6. Groq ≤ 50% quota giornaliera media (rpd 100 → ≤50, tpd 200000 → ≤100000,
   status 200);
7. Cloudflare ≤ 50% Neurons/giorno medi (≤5000, status 200).

## Gate tecnico per l'attivazione (flag resta `enabled=false` finché non risolto)

Motivo: il wiring manutenzione esistente **non consuma il free-pool**. Lo script
`scripts/fang-manutenzione-daily` (timer `fangbridge-manutenzione.timer`
04:30) esegue passi locali/HEAD-only e **non effettua alcuna chiamata FreePool
né scrive il ledger**; inoltre il runtime `FreePool` istanzia `Ledger()` in
memoria quando non gli viene passato un path persistente. Attivare `enabled=true`
ora non sarebbe "consumato in sicurezza", quindi è stato lasciato off e
registrato il gate.

Per attivare (futura decisione operator + wiring, non in questa fase):
1. wiring: `scripts/fang-manutenzione-daily` deve chiamare FreePool con alias
   `maintenance`, `data_class=public`, su un **ledger runtime persistente**
   `~/.deepseek/logs/free-pool-ledger.sqlite3` (0600, distinto dal contract
   ledger `free-pool-contract-ledger.sqlite3`), `purpose` per run;
2. timer verificato attivo in una sessione con bus utente disponibile
   (`systemctl --user is-enabled/status fangbridge-manutenzione.timer`): in
   questo ambiente headless il bus DBus utente è assente, quindi lo stato
   `enabled/active` del timer **non è stato verificato** (solo i file unit su
   disco letti);
3. rollback documentato e reversibile: riportare `enabled = false`, commit,
   nessuna migrazione dati;
4. solo dopo 1-3: `enabled = true` e T0 = primo 04:30 successivo.

## File Fase 52 (repo, commit locale, nessun push)

- `scripts/fang-fase52-report` — runner read-only deterministico.
- `tests/test_fase52_report.py` — test offline (ledger sintetico, nessuna rete).
- `docs/72-fase52-osservazione.md` — questo documento.
- aggiornamenti: `docs/ARCHITECTURE.md`, `docs/COESIONE.md`,
  `docs/REGISTRO-SCARTI.md`.

## Verifiche eseguite

- pytest `tests/test_fase52_report.py`: 6 passed (venv fangbridge, Python 3.14).
- ruff pulito, mypy pulito su `scripts/fang-fase52-report`.
- Runner fail-closed su ledger assente (exit 2, INSUFFICIENT) e read-only
  verificato (il ledger non viene modificato, test dedicato).
- Nessuna chiamata live a pagamento eseguita in questa fase.

## Fase 52b — wiring attivo, osservazione in delay (NON completata)

Data wiring: 2026-12-22. Test: `pytest tests/test_fase52_report.py
tests/test_fase52b_maintenance.py` → **10 passed** (6 report + 4 wiring).

- **Wiring attivo**: `scripts/fang-manutenzione-daily` esegue il passo
  `free-pool-maintenance` che chiama `run_maintenance_pool()` (modulo
  `src/fangbridge/free_pool/maintenance.py`), alias `maintenance`,
  `data_class=public`, `paid_fallback=false`. Segreti risolti per NOME (mai
  valori) dal wrapper `fangbridge_secrets` nel sottoprocesso.
- **Ledger runtime persistente**: `~/.local/state/fangbridge/
  free-pool-ledger.sqlite3` (0600), distinto dal contract ledger. Gate
  difensivo max 1/giorno; outcome registrato per ogni chiamata (success →
  `unused`, errore → `error`, nessuna riga `unknown` residua).
- **Flag**: `enabled = true` (config/free-pool.toml), attivato.
- **T0 = 2026-12-23T04:30:00+01:00 (CET)** — fissato.
- **Gate delay invariati**: T0+1 2026-12-24 04:30 (smoke tecnico), T0+3
  2026-12-26 04:30, T0+7 2026-12-30 04:30, T0+14 2027-01-06 04:30 (finale).
- **Rollback documentato**: `enabled = false` + commit, nessuna migrazione dati.
- **Osservazione NON completata**: avviata, nessun run ancora osservato;
  nessuna decisione di merito presa.
- Caveat invariato: stato `enabled/active` del timer systemd utente non
  verificabile in ambiente headless (bus DBus assente, solo file unit letti).
