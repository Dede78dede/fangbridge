# Fase66 — Osservabilita locale (2026-12-24)

Modulo `src/fangbridge/observability.py`, CLI `scripts/fang-observability
[--days N] [--json]`, sola lettura ledger metadati free-pool/embed-shadow/
proxy-shadow. Nessun prompt/risposta/segreto letto. Alert locali quota RPD
>=80%, success rate <50%, copertura outcome <50%, breaker aperto. Costo
free/trial = 0 dichiarato; costo paid non registrato nei ledger, non stimato.

Evidenza reale 14 giorni al 2026-12-24: free-pool 5 chiamate/1 successo,
token 78/8, latenza p50 10056 ms p95 31349 ms, outcome error 4 quality 1,
copertura outcome 1.0, errori transport 4; embed shadow 18/18 successi,
p50 856.9 ms p95 13500 ms; proxy shadow 3/3, token 46/24, p50 2178 ms.
Alert: success_rate cloudflare 0/1, ovh-anon 0/2. Campioni piccoli: alert
operativi, non promozione provider.

Registro scarti: nessuna nuova adozione/scarto in Fase66; dati reali sopra
confermano OVH/Cloudflare maintenance fragili su DNS/transport, Cohere/
Cloudflare embed shadow utili PUBLIC, proxy shadow non live.

Power: corretto governor boot. Unit `fangbridge-max-performance` ora chiama
script dedicato `/usr/local/sbin/fangbridge-max-performance`; verificato
enabled/active, governor performance, Wi-Fi power_save off, systemd verify ok.

Test: `tests.test_fase66_observability` 1 passed. Nessun daemon/monitor
nuovo, nessuna attivazione live, pinning esclusa, nessun push.
