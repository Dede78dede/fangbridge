# Confini repo FangBridge — 2026-12-21

| Area | Dimensione | Tracciato git | Riferimenti/uso | Decisione Fase 19 |
|---|---:|---:|---|---|
| models/ | 1,1G (qwen gguf 941M, MiniLM onnx 87M) | 0, gitignore models/ | embedding.py, download_model.py, test-local-model.sh | Resta su disco fuori git, nessun spostamento: path attesi dal codice |
| rust-dbus-bridge/ | 456M, quasi tutto target/ | src/Cargo 3 file; target 1369 file rimossi solo da indice | dbus-bridge MCP sperimentale | gitignore target/, file intatti su disco, sorgenti tracciati |
| logs/ | 149M | 0, gitignore logs/*.log | logrotate user, audit separato | Resta fuori git, rotazione esistente |
| data/ | 141M (memory.db 87M, fangbridge.db 24M, backup_old_dbs 24M) | 97 file sorgente/playbook | Engram/core, playbooks | DB gitignored, playbook tracciati, nessuna cancellazione |

Verifica: nessun file cancellato; rimozione target solo `git rm --cached`.
Rollback confini: `git restore --staged .` prima del commit; dopo commit revert del commit, file su disco invariati.
