# Fase258 — Pattern Gocker utili shadow/documentale

Data: 2026-12-29. Approvazione operator: implementare solo i pattern
utili del report 256, nessun Gocker/Docker socket/installazione su
local-host. Stato: shadow deterministico locale zero-token, nessun daemon,
nessun live/default, core-lite invariato. Batch D sentinel/code_agent,
pinning e `browseruse_sandbox.py` restano fuori da questa fase.

## Verdetto componente

- `boracomet/gocker`: **OBSERVE** (macchina separata futura), componente
  non adottato su local-host: PaaS root giovane, superficie terminale/file/
  firewall/cloud/auto-update, duplica Git+CI+systemd, secondo stato.
- `lunguini/gocker`: **SCARTATO per local-host**, pattern profili adottato.
  Su Linux niente microVM Apple: containerd/nerdctl + socket API,
  sandbox 4 GB oltre la RAM totale, secret/session forwarding contrario
  al modello FangBridge.
- Runtime didattici (`shuveb/containers-the-hard-way` ecc.): solo
  checklist concettuale negative test, mai runtime, licenza assente.
- `dinoba/markbates/pommee` gocker: **SCARTATI** (log ES/Kafka, Go
  obsoleto, TUI socket Docker senza LICENSE verificata). Socket Docker
  = controllo root host: mai a modello/TUI/sandbox.

## Pattern implementati (`fang-deploy-patterns`, shadow)

Modulo `src/fangbridge/deploy_patterns.py` stdlib, CLI
`scripts/fang-deploy-patterns`, config dichiarativa
`config/deploy-patterns.json`.

1. **Deploy plan/diff senza segreti**: manifest
   `fangbridge.deploy-manifest/1` (app, version, runtime
   systemd-user/loopback-http/static, host solo loopback, porta,
   health_path, `env_names` solo nomi, data_class public/internal).
   Diff current->desired deterministico ordinato, valori redatti con
   hash sha256/16, `plan_hash`, `apply_allowed=false`,
   `requires_operator_gate=true`. Valori segreto-like, socket container
   (`docker.sock`, `DOCKER_HOST`, podman/containerd sock), host
   non-loopback, runtime docker e `auto_deploy/auto_apply/auto_update`
   rifiutati fail-closed. Sottocomando `apply` esiste solo per rifiutare.
2. **Health-gated rollback plan**: `evaluate_health` puro su probe
   gia' raccolte (nessuna rete nel modulo), ratio/latenza, probe vuote
   = fail-closed. Rollback solo proposto: `needed` se health fail,
   `auto_apply=false`, `destructive=false`, gate operator, nessun retry
   in loop, nessuna cancellazione dati.
3. **Preview TTL dati sintetici**: TTL obbligatorio 60-86400 s,
   `synthetic=true` e data_class public obbligatori, solo loopback,
   porta effimera o 1024-65535, segreti esclusi, cleanup dichiarato
   (stop a scadenza, rimozione stato sintetico, report PSS/outcome).
4. **systemd socket activation template**: genera testo `.socket`
   (`ListenStream=127.0.0.1:<port>`, Accept=no) e `.service`
   (NoNewPrivileges, PrivateTmp, ProtectSystem=strict, MemoryMax
   32-1400 MB). `installed=false`, `enabled_by_default=false`,
   nessun daemon residente: installazione/abilitazione solo manuale
   gated, poi misura PSS idle contro avvio manuale. ExecStart assoluto
   senza metacaratteri shell ne' socket container.
5. **PSS scenari completo**: categorie panel+runtime+app (+build nello
   scenario build), scenari idle/load/build, totale e budget RAM
   3420 MB. Scenario incompleto = `incomplete-never-compare`, mai
   confronto sul solo pannello/processo principale (lezione benchmark
   Gocker 45 MB idle vs 1034 MB totale con app+engine).
6. **Profili sandbox dichiarativi** shared/hybrid/full:
   shared=bwrap workspace selezionato, egress proxy allowlist, dummy
   token interno (mappa osservazione/controllato/public-web);
   hybrid=Podman rootless opt-in gated, mount minimi, niente socket,
   niente secret-forward, cap 900 MB; full=macchina separata/VM,
   `available_on_local_host=false`, microVM locale finta rifiutata.

## Test negativi

`tests/test_fase258_gocker_patterns.py`: segreti nel manifest e in
output (solo hash), socket Docker in manifest/ExecStart/profilo,
auto-deploy e CLI apply rifiutati, host 0.0.0.0 rifiutato, preview
TTL 0/eccessivo/non sintetico/non public/non loopback rifiutata,
health vuota fail-closed, rollback non distruttivo gated, PSS
incompleto mai confrontato e over-budget, profilo secret-forward e
microVM-local rifiutati, catalogo/componenti shadow coerenti.

## Gate futuri

Promozione da shadow solo con outcome reali misurati (plan usati,
preview con PSS, socket activation idle vs manuale) e gate operator,
come ogni shadow. Riconsiderare boracomet/gocker solo su macchina
separata con bisogno reale multi-app, audit, release pinnata,
auto-update off, backup/rollback provati (gate report 256).
