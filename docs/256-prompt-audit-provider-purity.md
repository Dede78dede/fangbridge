# Fase256 — prompt-audit locale + provider-purity PUBLIC (shadow)

Data: 2026-12-29. Origine: report 253 (audit prompt/API, valore per
FangBridge). Metodo Anthropic e pattern AgentCompass/llm-api-purity-check
adottati, componenti esterni **non** installati: prompt-optimizer MCP e
promptograph scartati, AgentCompass e llm-api-purity-check observe/
quarantena (REGISTRO-SCARTI). Nessun residente/default nuovo: entrambi
**shadow**, core-lite invariato. Batch D sentinel/code_agent, pinning e
`browseruse_sandbox.py` non committato restano fuori da questa fase.

## `fang-prompt-audit` — read-only zero-token

`scripts/fang-prompt-audit [--root .] [--surface REL ...]` stampa JSON
su stdout e non scrive nulla: `--apply`/`--out` rifiutati (exit 2),
nessun import di rete, nessun modello. Superfici di default:
istruzioni (`instructions.md`, `AGENTS.md`, `CLAUDE.md`,
`global_compact.md`, `instructions/`), `hooks/`, `skills/`,
`config/tool-catalog.json`, `config/component-state.json`; cap
400 file / 512 KB per file.

Esclusioni obbligatorie, solo conteggiate: `.env`, fonte segreti,
credenziali, nomi con secret/token/password/api-key, sessioni, memoria
personale, DB runtime, symlink. I pattern segreto nelle superfici
scansionate producono finding redatti: conteggio + hash evidenza,
**mai estratto**.

Finding deterministici `file:line` con hash evidenza SHA-256 (12 hex),
confidenza, azione proposta, risparmio token stimato e rischio
regressione `unknown_until_ab`: booster/enfasi, rituali di riverifica,
delega/review obbligatori, scratchpad manuale, segreto-nel-prompt,
egress INTERNAL/SECRET candidato, azione push/spesa senza gate
candidato, riferimenti stale `scripts/fang-*`/`docs/*.md`/`src/...`/
`config/...`, duplicazioni esatte di righe normalizzate. Keep-list:
righe portanti (sicurezza, classe dati, segreti, gate operator, rollback,
completamento) non sono flag booster/rituale. Inventario per file con
byte, token stimati (byte/4) e SHA-256 completo (definition hash).

Limiti onesti: finding = candidati, non verità; "obsoleto" dipende dal
modello target. Nessuna cancellazione senza A/B su outcome reali
(beneficio ≥10%, zero critici, nessuna regressione) e gate operator.
Niente potatura percentuale: il claim Anthropic −80% riguarda il system
prompt interno Claude Code, non FangBridge.

## `fang-provider-purity` — solo PUBLIC, gate+cap o zero chiamate

`scripts/fang-provider-purity status` (metadati dichiarati, nessuna
rete, nessuna chiave letta) e `run --provider NOME --operator-ok`.
Config dichiarativa `config/provider-purity.json`: **vuota di default**
(nessun provider dichiarato/consentito = nessuna chiamata possibile).
Per provider servono: `declared` + `consent`, `data_class: public`,
origine HTTPS esatta (allowlist, niente path), modello dichiarato e
tutti i cap entro hard-cap (`max_probes` ≤4,
`max_tokens_per_probe` ≤64, `max_response_bytes` ≤65536,
`timeout_s` ≤30, `daily_token_cap` ≤2000). Gate o cap assenti =
rifiuto prima di qualunque chiamata.

Probe a payload PUBLIC costanti (nessun testo utente: INTERNAL/SECRET
non entrano per costruzione, `--data-class` diverso da public
rifiutato): canary identità, structured JSON, tool fidelity (tool
`echo` tipizzato), canary gerarchia system/user. Segnali deterministici:
model echo mismatch, canary mancante/leak, JSON extra/non-JSON, tool
call mismatch, usage incoerente/assente. Risposta mai riportata grezza:
solo hash, byte, model echo e usage numerico.

Chiave, se dichiarata (`key_env` = solo nome): letta dal processo dalla
fonte segreti `~/.config/fangbridge/secrets.env` solo se permessi
600/400, iniettata in header verso l'origine allowlist; mai in argv,
log, report, contesto modello o Git. Redirect negati, timeout e cap
byte su risposta, prenotazione pessimistica token contro cap
giornaliero in stato fuori repo
(`~/.local/state/fangbridge/provider-purity.json`, 600), breaker dopo
3 fallimenti 429/5xx/timeout (1 h), nessun retry.

Limiti onesti: segnale probabilistico shadow, non prova di purezza
(un proxy avversario può riconoscere i probe). Anomalia ripetuta →
breaker/quarantena; promozione/demozione solo gate operator. Per relay
non fidati: chiave temporanea revocabile creata da operator. Nessun
upload a verificatori online terzi.

## Conteggi e integrazione

Catalogo +2 (`prompt-audit`, `provider-purity`, entrambi shadow) e
componenti +2 shadow; COESIONE aggiornata; test
`tests/test_fase256_prompt_audit_purity.py` in gate+coverage CI,
manifest CI rigenerato. Numeri esatti nella chiusura di fase.

## Rollback

Rimuovere le due entry da catalogo/componenti e i due script: nessun
residente, nessuno stato runtime nel repo (stato purity fuori repo,
cancellabile). Provider dichiarati in config tornano a zero chiamate
con `providers: {}`.
