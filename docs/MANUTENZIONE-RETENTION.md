# Manutenzione giornaliera e retention (2026-12-22)

Decisione operator: FangBridge NON fa manutenzione ogni 15/30 minuti.
Una sola volta al giorno, solo con token di provenienza gratuita.

## Timer

- Unico timer FangBridge di manutenzione: `fangbridge-manutenzione.timer`
  user, `OnCalendar=*-*-* 04:30:00`, `Persistent=true` (recupera se il PC
  era spento), ritardo casuale fino a 10 min, nice/idle IO.
- Disabilitati (unit conservate, riattivabili): cache-warmer, hands,
  health, log-analyzer, quota-optimizer, jules-scheduler, self-healing,
  vacuum, rule-learner, provider-health, sentinel.
- Restano fuori manutenzione: `fang-connessioni.timer` (solo al boot) e
  `deepseek-pin-monitor.timer` di sistema orario (monitor rete 0 token,
  rimuove il pinning DeepSeek quando ExampleISP ripara il routing).

## Gate token gratuiti (`scripts/fang-manutenzione-daily`)

- Nessuna chiamata LLM a pagamento: le chiavi `*_API_KEY` sono rimosse
  dall'ambiente dei sottoprocessi.
- provider-health: solo HEAD senza autenticazione (0 token).
- Passi con modello solo locale gratuito verificato (Ollama su localhost
  gia' in ascolto, es. embedding cache-warmer): se non disponibile il
  passo e' saltato e loggato, nessun fallback a pagamento, nessun avvio
  di servizi pesanti.
- Passi: provider-health, sentinel, health, self-healing (solo
  engram-http+idle, mai riavvia servizi fermi per decisione), log-analyzer,
  quota-optimizer, hands-health, rule-learner, jules, db-vacuum,
  retention, cache-warmer condizionale.
- Log JSONL `logs/manutenzione-daily.jsonl`, lock anti-sovrapposizione,
  timeout per passo. Dry-run: `scripts/fang-manutenzione-daily --dry-run`.

## Retention programmata (`scripts/fang-retention`)

Nessuna cancellazione immediata: candidati in manifest
(`data/retention-manifest.json`) con grazia 30 giorni, cancellazione solo
a grazia scaduta se ancora oltre soglia. Dry-run default, `--apply` nella
manutenzione giornaliera. Pin in `data/retention-pin.txt`.

| Ambito | Soglia candidato | Protezioni |
|---|---|---|
| `~/.cache/codex-runtimes` 1,5G | non toccato >45 giorni | cache rigenerabile |
| `~/.deepseek/models` 1,1G | file >90 giorni | all-MiniLM pinnato (embedding) |
| `~/backups-fangbridge` 355M | oltre 25 recenti e >120 giorni | mai openfang/skills-archive, secrets, sessioni, README |
| `~/.openfang` 110M | >180 giorni e archivio presente | archivio consultabile resta |

Primo candidato (2026-12-22): qwen2.5-1.5b gguf 986 MB, cancellazione
programmata dopo 2027-01-21 salvo pin. codex-runtimes usato 2026-12-20:
non candidato finche' resta in uso.

## Tailscale relay nyc (decisione)

UDP e NAT mapping ok su local-host, DERP vicino Parigi, ma il peer muse e' in
relay nyc e il ping diretto va in timeout: collo lato peer/VM, non
forzabile da local-host. Raccomandazione adottata: lasciare relay (funziona,
latenza accettabile per SSH), hotspot mobile come bypass, nessuna
modifica porte/NAT sul router ExampleISP. Riverificare solo se la latenza
diventa un problema reale d'uso.

## Rollback

Backup unit in `~/backups-fangbridge/manutenzione-daily-20261222/`.
Riattivare un timer: `systemctl --user enable --now fangbridge-<nome>.timer`.
Fermare la retention: rimuovere il passo dal wrapper o pinnare i percorsi.
