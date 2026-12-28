# Report finale FangBridge/CodeWhale — Fase 24 integrity e punto situazione

Data: 2026-12-21. Nessun push in questa fase. Repo `example-owner/fangbridge` privato; locale avanti 6 su origin prima del commit Fase 24.

## 1. Executive summary

CodeWhale 0.10.5 è l'unica interfaccia operativa di operator, su DeepSeek diretto `deepseek-v4-pro` con OpenRouter fallback. FangBridge è backend selettivo collegato tramite MCP, hook, skill, meta-router, policy/audit e segreti least-privilege. OpenFang è spento, riattivabile e archiviato consultabile. Ogni server sperimentale è stato testato a contratto, classificato, promosso nelle configurazioni reali oppure escluso/eliminato con registrazione. Residuo sperimentale: 0. Demoni attivi: solo Engram e idle, più timer oneshot. Agenti/subagenti CodeWhale sono in full mode con scrittura, gate L1 anti-distruttivo e audit attivi; i segreti restano ai processi, mai nel contesto del modello.

Integrity Fase 24: doctor pulito, smoke DeepSeek OK, contratto profili core 7/7, coding 25/25, memoria 7/7, web 8/8, proattivo 12/12, nicchia 14/14, telefono 2/2, privilegiato 19/19, sperimentale 0/0; fast suite 83 passed/3 skipped; ruff gate hooks verde; hook test rc=0; memoria unificata funzionante; trigger meta-router coerenti; nessuna unit failed. Fix applicato: terminato processo dashboard orfano su 4203, residuo di test, ripristinando porte chiuse bridge/websocket/OpenFang.

## 2. Timeline fasi 0–24

| Fase | Esito | Stato git |
|---|---|---|
| 0 Sicurezza/git | gitignore, untrack segreti/runtime, commit tematici, config sanificata, shell_exec remoto chiuso | pushato privato |
| 1 Runtime | unit stdio morte disabilitate, provider fantasma 4201 rimosso, timer diradati, limiti TUI, logrotate | pushato |
| 2 Nucleo MCP | core iniziale 5, catalogo 115, profili opt-in | pushato |
| 3 Matrice L0–L4 | audit JSONL unico L1/L3, matrice documentata | pushato |
| 4 Qualità | venv, fast suite, ruff/mypy misurati, CI realistica | pushato |
| 5 Documentazione | README/ARCHITECTURE/DECISIONS, doctor pulito | pushato |
| 6 OpenFang B+D | spento riattivabile, archivio consultabile 9.925 memories/63.507 audit, sostituzione componenti esistenti | pushato |
| 7 Skills/data | skills archivio+manifest fuori repo, playbooks/docs committati, credenziali gitignored | pushato |
| 8 Residuo | 63→0, archivio, confini deploy | pushato |
| 9 Scan/suite/audit | 2.248 test raccolti, bug TieredMemory/SemanticCache/sentinel corretti | pushato in Fase 11 |
| 10 Segreti | wrapper MCP least-privilege, env vuote rimosse, audit nomi | pushato in Fase 11 |
| 11 Integrity/ruff | 530 fix sicuri, push completo HEAD d5359db | pushato |
| 12 Memoria unificata | fang-memory-search Engram/memory.md/OpenFang read-only | pushato |
| 13 Gateway/router | metriche JSONL, tenere entrambi, osservazione 2 settimane | pushato |
| 14 Catalogo MCP | contratto profili 15/15, potatura deprecated | pushato |
| 15 Hook mirati | gate MCP distruttivi deny/ask, audit, latenza misurata | pushato |
| 16 Demoni metriche | bridge/websocket/batch candidati spegnimento, Engram/idle tenere | pushato in Fase 17 |
| 17 Demoni + lotto 1 | solo Engram/idle attivi, sperimentali 19/20 | pushato |
| 18 Subagenti + lotto 2 | skill subagenti nativi, 20/20 | locale |
| 19 Confini + classifica 99 | contratto 98/99, classifica/registro scarti, rust target fuori indice | locale |
| 20 Proattiva A/B | 12 promossi config reali, chrome-devtools eliminato, full mode | locale |
| 21 D privilegiato | 13 promossi profilo opt-in con gate/approvazione | locale |
| 22 C/E + trigger | 16 promossi, trigger meta-router A–E | locale |
| 23 F/scarti/residui | residuo 50→0, 19 promossi, 31 esclusi, hook/demoni/script/trigger verificati | locale |
| 24 Integrity finale | verifiche end-to-end, dashboard orfano rimosso, report finale | commit locale, nessun push |

## 3. Architettura e configurazioni reali

- Interfaccia: CodeWhale TUI/CLI, provider DeepSeek diretto, modello deepseek-v4-pro, fallback OpenRouter; doctor: credentials and endpoints clean.
- Core MCP reale `mcp.json` 7 server: Engram, codebase-memory, sys-core, llm-gateway, fangbridge-meta-router, fangbridge-diag, fangbridge-contract.
- Profili reali: coding 25, memoria 7, web 8, telefono 2, privilegiato 19, proattivo 12, nicchia 14, core 7, sperimentale 0. I profili si applicano con `fang-mcp-profile apply <profilo>` e riavvio sessione CodeWhale.
- Catalogo: 114 voci; active 75, excluded 31, experimental 5, deprecated 3. I 5 core esterni al catalogo sono Engram/codebase-memory/sys-core/llm-gateway/meta-router. Nessun active fuori profilo, nessun excluded in profilo attivo.
- Directory: `~/.codewhale` runtime/config/sessioni/secret store; `~/.deepseek` repo FangBridge e radici legacy lette da CodeWhale; `~/.config/fangbridge` fonte segreti; `~/.openfang` spento/archivio; backup in `~/backups-fangbridge/`.
- Rete DeepSeek: pinning monitorato su local-host per blackhole ExampleISP verso IP ufficiale; monitor boot/orario con auto-rimozione se IP ufficiale torna funzionante. Altri dispositivi casa non coperti dal pinning.

## 4. Server promossi/esclusi

Classifica 99 sperimentali: A coding/ops 32, B memoria 9, C web/dati 3, D privilegiato 16, E nicchia 18, F duplicato/non promuovere 20, G fail 1. Contratto 98/99; chrome-devtools eliminato su decisione operator.

Promozioni dopo test tool reali: A/B 12, D 13, C/E 16, residuo Fase 23 altri 19. Esclusi registrati 31 in Fase 23 più non promossi precedenti, deprecated unified-gateway/unified-memory/metaorch, experimental residui catalogo roma/mixture/mcp-base/hcm/ollama-stream non in profili attivi. Dettaglio per server, strategia, interazioni, rischi e soluzioni: `docs/CLASSIFICA-99-SERVER.md` e CSV sul PC. Motivi/riattivazione scarti: `docs/REGISTRO-SCARTI.md`.

## 5. Hook, demoni, timer, script, trigger

Hook registrati 7: message_submit, tool_call_before gate, turn_end telemetry, on_error, subagent_spawn, subagent_complete, health_refresh; `continue_on_error=true`, fail-open dichiarato. Gate L1: deny distruttivi shell/MCP wipe/format/drop, ask delete/remove/shell/exec/send/install/merge/write/upload, allow lettura. Audit `logs/negation-audit.jsonl`. Legacy pre/post-turn esclusi registrati.

Demoni attivi: Engram 7437 health ok, idle attivo. Spenti riattivabili: tui-bridge, websocket, batch, OpenFang daemon/local. Porte 4200/4203/4204/50051 chiuse dopo fix dashboard orfano; 7437 e Ollama 11434 solo localhost. Timer oneshot attivi con ultimo esito success: provider-health, sentinel, cache-warmer, hands, self-healing, health, log-analyzer, quota-optimizer, jules, vacuum, rule-learner. Nessuna unit failed.

Script `~/bin` integrati: fang-daemon-metrics, fang-gateway-metrics, fang-mcp-contract-test, fang-mcp-profile, fang-mcp-run, fang-memory-search, fang-proactive-metrics, fang-secrets, openfang-search. Script repo utility manuali classificati/esclusi dal proattivo in Fase 23.

Trigger meta-router `fang_propose`: contesto/intento → categoria/profilo/sequenza read-only-first; soglia anti-rumore 0.55; D approval_required=true; F/G mai proposti, fallback diag+epistemic. Payload Fase 24 coerenti per debug codice, memoria, telegram privilegiato, debate/openfang/roma fallback, geocoding web, prompt nicchia. Metriche proposte/outcome JSONL.

## 6. Segreti e full mode

Fonte unica `~/.config/fangbridge/secrets.env`, dir 700 file 600, 26 variabili, symlink compatibilità, helper `fang-secrets`, loader. Wrapper `fang-mcp-run` carica solo variabili nominate per server da mappa 600; audit `secret-access.jsonl` registra nomi/mancanti, mai valori. Provider key CodeWhale nel secret store. Subagenti usano `fang-secrets run -- comando` con approvazione, senza stampare valori.

Full mode attivo su decisione operator: `permission_posture="full-access"`, `approval_policy="never"`, `sandbox_mode="danger-full-access"`, backup/rollback documentati in Fase 20. Rischio residuo: scrittura ampia degli agenti; mitigazioni gate L1, audit, segreti least-privilege, profili privilegiati opt-in. Rollback consigliato a on-request/workspace-write se non servono prove.

## 7. Test e metriche Fase 24

- Git: master avanti 6 prima commit Fase 24, working tree pulito a inizio verifiche.
- Doctor pulito; smoke DeepSeek OK.
- Contratto: core 7/7, coding 25/25, memoria 7/7, web 8/8, proattivo 12/12, nicchia 14/14, telefono 2/2, privilegiato 19/19, sperimentale 0/0.
- Fast suite: 83 passed, 3 skipped, 1 warning deprecation. Suite completa 2.248 non rieseguita integralmente per test Ollama/embedding pesanti; marker slow per notturna.
- Ruff gate hooks E722/S602: verde. Debito mcp-servers bare-except/stile/mypy/bandit documentato, nessun refactor massivo.
- Memoria unificata: query FangBridge restituisce Engram+memory.md.
- Metriche gateway: 32 eventi; meta-router fang_propose 21 ok latenza mediana 0.9 ms; llm_gateway_call DeepSeek 1 ok 1926.9 ms, altri provider misurati.
- Metriche proattive: 39 proposte storiche inclusi eventi pre-potatura; da interpretare con data.
- Sistema: RAM 3.3 GiB, disponibile 1.5 GiB, disco 62%, load elevato durante test.

## 8. Git e push pendenti

Origin HEAD noto 9c9a942 (Fase 17). Locali non pushati: Fase 18 58fd141, Fase 19 1f222c6, Fase 20 52703b2, Fase 21 57d967d, Fase 22 3ec3a8e, Fase 23 5a0fc37, più commit Fase 24 da creare. Regola operator: push sempre e solo repo privato, verifica PRIVATE immediatamente prima. Nessun push eseguito in Fase 24.

## 9. Rischi e debito

- Full mode: massima operatività, rischio scritture indesiderate; gate fail-open non è confine di sicurezza.
- Hook latenza circa 100 ms e copertura pattern, non semantica completa.
- Suite completa non chiusa in un'unica run; test possono inquinare dati/submodule, debito Fase 9.
- Ruff/mypy/bandit debito mcp-servers: bare-except, shell=True, tipi.
- Gateway/router duplicazione parziale; decisione fusione solo dopo osservazione metriche.
- Timer hands/self-healing/sentinel possono riattivare componenti: sentinel già corretto per ollama, monitorare.
- Segreti `.env` in history repo privato: rotazione chiavi ancora aperta.
- Sudo temporaneo Muse root-equivalente ancora attivo: revoca aperta.
- ExampleISP: segnalazione formale solo tramite intestatario; pinning è workaround locale local-host.
- OpenFang/skills archivi: consultabili, non importati; revisione finale registro scarti possibile.

## 10. Registro scarti e aperti operator

Registro: `docs/REGISTRO-SCARTI.md` sul PC, con OpenFang, duplicati, demoni spenti, hands/metaorch/autonomy, skills git, server esclusi/eliminati, hook legacy, timer not-found, script manuali; motivo, evidenza, riattivazione.

Aperti decisionali operator: push Fasi 18–24; mantenere o revocare full mode dopo prove; rotazione chiavi; revoca sudo; segnalazione ExampleISP tramite intestatario; osservazione gateway/demoni; revisione finale scarti; suite notturna completa.

## 11. Roadmap

### Fase 25 proposta — controllo scan manuale moduli e pulizia

Obiettivo: inventario e lettura manuale controllata di tutti i moduli, pulizia sicura a lotti, senza rompere integrazione CodeWhale/meta-router.

1. Inventario completo: `src/fangbridge`, `mcp-servers`, `hooks`, `automations`, `scripts`, unit/timer, config reali; conteggi file/LOC, entry point, import graph, riferimenti da config/profili/trigger/skill.
2. Lettura manuale campione e critici: core MCP, meta-router, gateway, policy/hook, segreti wrapper, memoria, demoni Engram/idle, server promossi A–E; schede funzione/interazioni/rischi.
3. Duplicati/dead code/import inutilizzati/codice legacy; confronto con registro scarti e classifica 99.
4. Ruff/mypy/bandit per modulo, priorità severità e superficie privilegiata; niente fix massivi ciechi.
5. Pulizia sicura a lotti piccoli: un lotto per area, backup, test contratto/fast suite mirati, config reali aggiornate, registro scarti per rimossi, commit locale per lotto, nessun push senza approvazione.
6. Criteri accettazione: doctor pulito, smoke OK, contratto profili verdi, fast suite verde, gate L1/audit, segreti wrapper, trigger payload coerenti, demoni solo Engram/idle, residuo nominato zero o decisioni operator esplicite.
7. Output: inventario moduli, mappa duplicati/dead code, piano lotti, report per lotto, aggiornamento classifica/registro/config.

Roadmap successiva: push privato approvato, suite notturna completa, osservazione metriche gateway/proattive 2 settimane, revisione scarti, rotazione chiavi, revoca sudo, ExampleISP intestatario.

## 12. Comandi operativi e rollback

```bash
codewhale config doctor
~/bin/fang-mcp-profile current
~/bin/fang-mcp-profile apply coding   # poi riavviare sessione CodeWhale
~/bin/fang-mcp-contract-test coding
~/bin/fang-memory-search "query" 5
~/bin/fang-secrets check
~/bin/fang-secrets run -- comando     # segreti ai processi, mai stampare valori
~/bin/fang-daemon-metrics
~/bin/fang-gateway-metrics
~/bin/fang-proactive-metrics
systemctl --user enable --now fangbridge-tui-bridge.service fangbridge-websocket.service fangbridge-batch.service
systemctl --user enable --now openfang-daemon.service openfang-local.service
```

Rollback full mode: ripristinare backup config Fase 20 o impostare posture on-request/workspace-write e approval on-request, poi doctor+smoke. Rollback profili: backup in `~/backups-fangbridge/fase*/`, riapplicare profilo precedente e riavviare CodeWhale. Rollback git locale: reset soft al commit precedente solo su decisione operator; nessun push/rewrite senza approvazione.

## 13. Riferimenti report

Report locali `workspace/diagnostica-progetto-2026-12-21/00`–`36`, copie PC `~/.deepseek/docs/`. Chiave: 20 integrazione, 22 strategia, 31 classifica/confini, 32 proattiva A/B, 33 privilegiato, 34 web/nicchia/trigger, 35 F/scarti/residui, 36 questo report. Documents PC: `docs/CLASSIFICA-99-SERVER.md`, `docs/REGISTRO-SCARTI.md`, `docs/TRIGGER-META-ROUTER.md`, `docs/SECRETS.md`, matrice L0–L4.
