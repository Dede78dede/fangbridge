# Fase 49 PC local-host (2026-12-22)

Alleggerimento reversibile: earlyoom (-m 7) + oomd tuning, zram 2,5G zstd,
journal cap 200M/14gg, cache selettiva, gnome-software/localsearch/evolution
mascherati utente, Ollama on-demand (scripts/fang-ollama), iperf3 disabilitato,
timer manutenzione 30min (superato: daily 04:30, v. MANUTENZIONE-RETENTION.md), XFCE parallelo
(--no-install-recommends, GNOME intatto, sessione al login).

Rollback: backup in ~/backups-fangbridge/fase49-20261222-034049;
unmask servizi utente; systemctl enable --now ollama iperf3;
rimuovere drop-in /etc/systemd/{oomd,journald}.conf.d/fase49.conf e
/etc/systemd/zram-generator.conf; apt remove earlyoom xfce4 se deciso.
Sudo muse: revoca checkpoint operator (accesso alternativo non verificato).
