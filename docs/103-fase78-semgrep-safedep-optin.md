# 103 — Fase78 Semgrep/SafeDep CLI opt-in

Data: 2026-12-24. Gate doc98 eseguito: **opt-in** entrambi, CLI
occasionali effimere fuori repo/core/default, nessun daemon/MCP,
nessun push, pinning esclusa, CodeWhale non usato. Pin macchina in
`config/p1-pins.json`; stato in `config/p1-gate-registry.json` +
`config/component-state.json` (`semgrep-local`/`safedep-vet`
`opt_in`, altri 8 candidati P1 restano blocked/not_installed).

## Pin, hash, licenze (audit 2026-12-24)

| Tool | Versione | Artefatto | SHA-256 | Licenza |
|---|---|---|---|---|
| Semgrep | 1.190.0 (PyPI 2026-12-17) | wheel manylinux_2_34_x86_64, 74.507.723 B | `6a93bd55b979c9bbb9297bc30d6df287e38ddb77fc4102ea03247075d751cadb` | motore LGPL-2.1; regole solo locali proprie, nessun pack registry (Rules License v1.0 non adottata) |
| SafeDep vet | v1.20.0 (GitHub release, non alpha) | `vet_Linux_x86_64.tar.gz`, 63.501.203 B | `cb875389498d7a4cb6f0edda19ae18e976739a8f88187f994ccb8396e925569c` | Apache-2.0 (LICENSE nel tarball) |

- Semgrep: wheel scaricata da files.pythonhosted.org (URL da
  metadata PyPI), hash verificato prima dell'install; venv isolato
  `~/.local/share/fangbridge/p1/semgrep-venv` (378 MB, Python
  3.14, 68 pacchetti: licenze metadata prevalenti MIT/Apache-2.0/
  BSD, 1 MPL-2.0, semgrep LGPL-2.1-or-later; dipendenze transitive
  risolte da PyPI al pin, freeze nel venv, non nel repo).
  Download su rete casa lento/stallato (resume curl): nessun
  impatto su hash finale.
- SafeDep: tarball + `checksums.txt` (SHA-256
  `70b9e262e3c496acbdb8ab04de7ead3ca77763904c2f933b784493249bdb220d`)
  verificati contro digest GitHub API e checksums release;
  binario estratto `~/.local/share/fangbridge/p1/safedep-vet/`
  `v1.20.0/vet` (196.249.616 B, SHA-256
  `d313ceba8c1760abe63edc54bced6cdc35c0aa5a9b101601a22cae629628d4fd`,
  `vet version` 1.20.0 commit 568cb0). Install totale p1 ~698 MB
  fuori repo (download+venv+vet): rollback = rimuovere
  `~/.local/share/fangbridge/p1` e revert commit Fase78.

## Wrapper e guard

- `scripts/fang-semgrep-local --data-class public|internal TARGET`
  (modulo `src/fangbridge/security_cli.py`): config fissa
  `config/semgrep-rules.yml` (8 regole proprie: shell=True,
  pickle, eval/exec, yaml unsafe, verify=False, SQL string-format,
  weak hash, subprocess senza timeout), `--metrics=off
  --disable-version-check --jobs 1 --sarif`, env senza segreti,
  timeout duro (default 120 s, exit 124), data-class `secret` e
  file con nome segreto rifiutati (exit 2), binario assente =
  `blocked_not_installed` exit 3, nessun auto-install. Nessun
  argomento passthrough: config registry/auto impossibile.
- `scripts/fang-safedep-public --data-class public TARGET`:
  solo PUBLIC fuori repo (manifest FangBridge INTERNAL rifiutato
  anche se dichiarato public), `--malware-query --enrich=true
  --insights-v2=false --code-dependency-usage-evidence=false
  --concurrency 1`, SARIF, HOME/XDG isolati sotto p1, env senza
  chiavi/token, timeout duro. Mai chiave, `cloud quickstart`,
  `connect`, token: nessun passthrough.
  - Evidenza chiave: con `--enrich=false` vet 1.20 scansiona
    **0/4** pacchetti per malware (falso senso di sicurezza);
    `--enrich=true` e' la query Community senza chiave verso
    `api.safedep.io` (insights-community; stringhe binario citano
    anche api.osv.dev/deps.dev, non osservati nei log verbose).
    Egress dichiarato: nomi/versioni PUBLIC a SafeDep/OSV.
- Regole test: fixture annotata
  `tests/fixtures/semgrep/semgrep-rules.py`; comando verificato
  `semgrep --test --metrics=off --disable-version-check
  --config <dir> <dir>` con regole+fixture copiate in dir temp
  (bug upstream 1.190.0: `--config <file>` in `--test` crasha
  IndexError in test.py).

## Eval (local-host N4200, jobs/concurrency 1)

Dettaglio macchina: `evals/fase78-semgrep-safedep.json`.

| Prova | Esito | Tempo | RSS picco |
|---|---|---|---|
| Semgrep `--test` regole | 8/8 pass | 9,53 s | 126,8 MB |
| Semgrep sintetico fixture | 9 finding, 9 TP annotati, 0 FP su casi ok: precisione 1,0 | 6,10 s | 133,8 MB |
| Semgrep repo subset `src/fangbridge`+`hooks` (100 file .py) | 3 finding shell=True dopo tuning (sotto) | 7,81 s | 134,4 MB |
| SafeDep sintetico clean (lodash 4.17.21) | malware 0, vulnerability-record 2 | 5,05 s | 123,4 MB |
| SafeDep sintetico malicious (event-stream 3.3.6, ua-parser-js 0.7.29) | rilevati 2/2: malware policy 4 + malicious-package 4 (duplicati package.json/lock) + vuln 2 | 6,61 s | 123,4 MB |

- Repo subset prima passata: 7 finding (3 shell=True, 4 SQL
  f-string DDL con identificatori da costanti interne:
  DROP TRIGGER/ALTER TABLE/DELETE FROM {table}). Classe FP
  dichiarata: regola SQL raffinata con `pattern-not-regex` DDL
  (bind param impossibili per identificatori), rerun 3 finding.
  Revisione: `sudo_manager.py` shell=True con comando interpolato
  = azionabile reale; helper `_sh` in alerting/metrics con
  comandi fissi = rischio basso ma design da rivedere. Precisione
  pattern 3/3, azionabile/review 3/3 (gate doc98 >=70% ok su
  questo subset; non e' prova di sicurezza, CE intra-file).
- SafeDep clean non e' "pulito" assoluto: lodash 4.17.21 ha 2
  vulnerability-record 2026, zero malware: distinzione registrata.
- Egress Semgrep: config locale + metrics/version off, socket
  sent 0 in `--test` (time -v). SafeDep egress solo query PUBLIC
  sopra; canary/guard testati (secret/internal/repo exit 2).

## Uso e gate aperti

```bash
scripts/fang-semgrep-local --data-class internal src/fangbridge hooks \
  --output /tmp/semgrep.sarif
scripts/fang-safedep-public --data-class public /tmp/lockfile-public \
  --output /tmp/vet.sarif
scripts/fang-p1-audit && scripts/fang-cohesion-check
```

Aperti (operator): push privato; eventuale uso su manifest
FangBridge reale (classificazione dipendenze PUBLIC da decidere,
oggi vietato dal wrapper); pack regole registry (licenza+egress,
oggi vietati); aggiornamenti versione solo con re-audit
pin+hash+licenza; pulizia download p1 se spazio serve.
