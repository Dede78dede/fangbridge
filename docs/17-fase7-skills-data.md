# Fase 7 — Skills/data: analisi e proposta (2026-12-21)

Sola analisi + gitignore runtime inequivocabile. Nessun commit skills/data, nessun push. Decisioni licenza/provenienza: operator.

## Residuo
568 file pendenti a inizio fase → 534 dopo gitignore runtime: skills 411, data 101, docs 10, hf-space 4, oracle-cloud 2, singoli 6 (3 modificati tracciati: file-frecency.jsonl, notes.txt, tasks/runtime/state.json).

## skills/ (411 untracked; su disco 434 file, 3,0 MB, 278 skill con SKILL.md)
- Estensioni: 377 .md, 19 .py, 16 .sh, 9 .mjs, resto misto.
- **LICENSE: 0**. Frontmatter: origin in 251/278 — ECC 194, community 41, ECC direct-port 8, altri autori nominati; homepage github.com/affaan-m/everything-claude-code in 8; campo license solo in 8.
- Duplicati per hash: 0. Scan pattern segreti (sk-/ghp_/AKIA/private key): 0 file.
- Uso reale: riferimenti in codice (fangbridge_skill_registry/detector/activator/orch/connector, hook message_submit) — la libreria è consumata dal sistema, non morta.
- **Rischio licenza**: provenienza prevalentemente terza (ECC/community) senza LICENSE locali. Repo privato riduce esposizione ma non elimina: commit = copia/redistribuzione interna, e se repo diventasse pubblico o condiviso, senza licenza verificata a monte sarebbe redistribuzione non autorizzata. Va verificata licenza upstream ECC prima di committare in blocco.

## data/ (129 untracked → 101; su disco 354 file, 135,6 MB)
- Runtime/DB: memory.db 79,7 MB, fangbridge.db 24,7 MB, backup_old_dbs 24,9 MB, chromadb, indici, cache — già in parte gitignored, ora coperti anche annidati.
- **Sensibili**: credentials.enc e google_token.pickle presenti untracked → ora gitignored esplicitamente (*.pickle, data/credentials.enc). Mai committare.
- Playbooks: 50 file .md/.toml, 0,4 MB, usati da fangbridge_playbooks.py — candidati commit (contenuto proprio presunto, da confermare).
- JSON di stato/registry: skill_registry.json 2,5 MB e decine di stato runtime (health, cache, history) — runtime rigenerabile, non sorgente.
- Scan pattern segreti su playbooks/json/md: 0 file.

## Resto
docs/ 10 report fasi (commit consigliato), hf-space/ 4 e oracle-cloud/ 2 (progetti separati, decisione), verify_all.sh (commit), test report txt (archivio/elimina), notes.txt modificato (decisione operator).

## Proposta tipizzata
| Categoria | Azione | Criterio/rischio |
|---|---|---|
| skills ECC/community | Archivio fuori repo + manifest provenienza, oppure commit privato solo dopo verifica licenza upstream | Licenza assente locale; uso reale via registry da disco, git non necessario al funzionamento |
| skills proprie (se identificabili) | Commit privato | Autore operator |
| data/playbooks | Commit privato | Contenuto operativo proprio |
| data JSON stato/registry | Gitignore (rigenerabili) o archivio snapshot | Runtime, rumore diff |
| data DB/chromadb/cache/credenziali | Gitignore (fatto) + backup fuori repo | Dimensione/sensibilità |
| docs fasi | Commit privato | Documentazione progetto |
| hf-space/oracle-cloud | Repo separati o commit cartella | Confini progetto |
| txt report/notes | Archivio o elimina | Effimeri |

## Applicato
Commit locale `d60956d` solo .gitignore: data/**/*.db*, chromadb/, indices/, semantic_cache_disk/, credentials.enc, *.pickle, *.lock, snapshots/, mcp.json.disabled, config.toml.* — scan segreti pulito, nessun push. Nota: config.toml.* copre anche eventuali template futuri con quel prefisso.

## Esecuzione Fase 7A (2026-12-21, decisione operator)

- Skills NON committate. Archivio fuori repo `~/backups-fangbridge/skills-archive-20261221/` (700/600): `skills.tar.gz` 1.056.850 byte, `manifest.json`/`manifest.md`, `SHA256SUMS` verificati. 278 skill: origin ECC 194, community 41, assente 27, ECC direct-port 8, altri 8; campo license 9, file LICENSE 0. Originali intatti in `~/.deepseek/skills`, `skills/` aggiunta a `.gitignore`.
- Commit locale `6df2b35`: 50 playbooks + 11 docs + `.gitignore` (62 file), scan segreti alta confidenza 0, nessun file credenziali/pickle/DB. Repo riverificato PRIVATE, nessun push, avanti 2 su origin (con `d60956d`).
- Residuo 63 file: data 51 (runtime/stato), hf-space 4, oracle-cloud 2, singoli 6.
