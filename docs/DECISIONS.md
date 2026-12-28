# Registro decisioni ed epistemico

Aggiornato 21 dicembre 2026. Stato: **dimostrato** = verificato sulla macchina;
**deciso** = scelta del proprietario eseguita; **pendente** = scelta aperta.

## Dimostrato

- Nessun lock di privilegi OS da CodeWhale/FangBridge: i blocchi percepiti erano
  gate applicativi progettati (approvazioni, guardian, policy).
- Gateway/memory MCP stdio sotto systemd muoiono su EOF stdin; porta 4201 mai aperta.
- Solo 11 dei 120 MCP registrati erano attivi; il problema era catalogo/routing
  duplicato, non costo di avvio di 120 server.
- Blocco DeepSeek da rete di casa localizzato dentro la rete ExampleISP (MTR), non in
  casa, non DNS, non reputazione del singolo IP pubblico.
- Modelli Ollama locali disponibili troppo piccoli per CodeWhale (tool calling).

## Deciso ed eseguito

- Push GitHub sempre e solo su repository privati (verifica prima di ogni push).
- Segreti: fonte unica fuori repo 700/600 + helper; niente password sudo generale.
- CodeWhale: DeepSeek diretto a pagamento come default, OpenRouter fallback.
- Policy remota default-deny senza `shell_exec`; audit JSONL unico L1/L3.
- Nucleo MCP 5 + profili opt-in; duplicati routing deprecated.
- Workaround rete: pinning hosts monitorato con auto-rimozione se l'IP ufficiale torna.

- **OpenFang Fase 6 B+D (2026-12-21)**: guscio spento riattivabile
  (`openfang-daemon`/`openfang-local` stop+disable, porte 4200/50051 chiuse)
  + sostituzione con componenti esistenti (memoria Engram, orchestrazione
  CodeWhale/meta-router, audit JSONL Fase 3, timer systemd). Archivio
  consultabile `~/backups-fangbridge/openfang-archive-20261221/`:
  tar `~/.openfang` con SHA256, export JSONL memories (9.925) e
  audit_entries (63.507) redatti, schema DB, README con query e rollback
  `systemctl --user enable --now openfang-daemon.service openfang-local.service`.
- **Posture CodeWhale (2026-12-21)**: confermata definitiva **on-request +
  workspace-write**; nessun profilo full-access automatico.
- **Push Fase 20–30 (2026-12-21)**: verificato origin == HEAD (c30b05d,
  Fase 30); nessun commit locale residuo. Repo privato confermato (API
  GitHub risponde 404 = non pubblico).

## Pendente (decisione proprietario)

- **Wrapper HTTP gateway** (opzione B): solo se il fallback free-tier diventa
  strategico, con test di contratto streaming/tool-calling.
- **Segnalazione ExampleISP formale**: solo tramite intestatario della linea.
- **Revoca sudo temporaneo** dell'agente di manutenzione a fine lavori.

## Rinviate (decisione operator, 2026-12-21)

- **Skills/data**: provenienza e licenze `skills/` (411 file), separazione
  playbook/runtime in `data/` (129 file), residuo git ~565 file.
  → Rinvio concordato: nessun blocco (suite verde), fase dedicata futura.
- **Rotazione chiavi** `.env` in history del repo privato.
  → Rinvio concordato: rischio limitato (repo privato); fase dedicata da
  pianificare con test dei provider.

## 2026-12-21 Fase 17 demoni

Decisione operator: tenere solo Engram e idle. `fangbridge-tui-bridge`, `fangbridge-websocket`, `fangbridge-batch` stop+disable riattivabili (`systemctl --user enable --now <unit>`). Timer lasciati attivi: nessuna evidenza sufficiente per spegnerli, nessuno chiaramente legato solo a bridge/batch.

## 2026-12-21 Fase 26 pulizia mcp-servers e coesione
Conferma operator: pulizia e test eseguiti, nessun push. F821 azzerati, docstring
complete, 1.393 fix ruff sicuri, indice globale `docs/COESIONE.md`. Debito
stilistico residuo dichiarato per lotti successivi.

## 2026-12-21 Ripresa sviluppo post-Fase 30

- **Push**: già completo — origin/master == HEAD == c30b05d. Nulla da pushare.
- **B1** (`memory_tiers._llm_extract` → `llm_gateway_call`): risolto in Fase 28
  e verificato — wrapper sync in `core/gateway.py` con fallback `prompt[:100]`
  e raise su errore provider. Chiuso.
- **B2** (WebUI bind): risolto in Fase 28 e verificato — default loopback
  `127.0.0.1`, override `FB_WEBUI_HOST` (`webui/server.py:963`). Chiuso.
- **Fase 1 Future Registry**: solo analisi preliminare read-only, nessuna
  implementazione — vedi `docs/43-fase31-analisi-future-registry.md`.
- **Nota**: `automations/scheduler-presence.json` era heartbeat runtime tracciato
  in git. **Risolto 2026-12-21**: aggiunto a `.gitignore` e rimosso dal tracking
  (`git rm --cached`), file resta su disco per lo scheduler esterno.
## 2026-12-22 Fase 40 ADR leggeri + Sphinx build-check + SBOM L1

Da ora le decisioni nuove che vincolano il futuro hanno un ADR
numerato in `docs/adr/` (indice `docs/adr/README.md`, template
MADR minimo, supersede invece di riscrittura; ADR 0005). Registrate
D1 pulseengine prototipo fuori repo (0006), D2 AgenticMemory edges
SQLite/RainEngine rinviato (0007), D3 ono-sendai rinviata (0008),
non-fare chiusi formalmente (0009: migrazione Rust, FIPS, SLSA
2/3+sigstore pubblico, PyPI, async merge, structlog big-bang, mypy
strict globale, gateway HTTP senza client, auto-avvii senza
evidenza, nuovi runtime, KG/RAG pesanti, SLM cervello), SBOM
CycloneDX deterministico da requirements.lock + provenance L1
locale non firmata, niente Rekor pubblico (0010), Sphinx solo
build-check CI con -W (0011). Questo file resta registro
storico/epistemico. Report docs/60-fase40-adr-sphinx-sbom.md.

## 2026-12-22 Fase 41 OTel GenAI schema export JSONL
Export locale stdlib-only schema fangbridge.otel-genai/1 da 6
sorgenti metriche esistenti, allowlist-only zero prompt/segreti,
off di default (--enable / FANG_OTEL_GENAI_EXPORT=1), niente SDK/
collector/dipendenze nuove (ADR 0012). Report
docs/61-fase41-otel-schema.md.

## 2026-12-22 Fase 42 marimo + OR-Tools opt-in

marimo e OR-Tools non installati su local-host (wheel 38,6/29,8 MB +
dipendenze pesanti, RAM 3,4 GiB): extra opt-in pyproject, notebook
Kaprekar .py con fallback stdlib, ottimizzazione discreta B&B
esatta con gap/timeout dichiarati e path CP-SAT pronto (ADR 0013).
Report docs/62-fase42-marimo-ortools.md. Nessun push (Fase 45).

## 2026-12-22 Fase 43 AgenticMemory edges read-only

Prototipo edges SQLite (ADR 0007) su copia DB, live intatto:
estrazione deterministica, FTS5+1-2 hop, MCP read-only experimental
disabled fuori profilo. Bench known-item masked: expanded
recall@5 0,90 < FTS5 0,95 (61 casi, corpus stress/duplicati):
gate non superato, promozione rinviata con condizioni in
REGISTRO-SCARTI, RainEngine resta dopo. Report
docs/63-fase43-agenticmemory-edges.md. Nessun push (Fase 45).

## 2026-12-22 Fase 44 DSPy trigger offline

DSPy non installato (LM locale debole/API senza budget): ottimizzazione
trigger equivalente stdlib offline, dataset anonimizzato dichiarato
(log proposte senza prompt/esiti). Holdout candidato 0,8714 vs regole
0,8571 ma 1 critico D: gate non passato, artefatto fuori runtime,
regole invariate. Report docs/64-fase44-dspy-trigger.md.
Nessun push (Fase 45).

## 2026-12-22 Fase 45 RAG simbolico Kaprekar

Baseline FTS5+simboli stdlib su corpus reale ~/kaprekar1 (manifest
hash, chunk teorema/formula, citazioni/stato sempre, indice in
memoria read-only): recall@5 0,9667 (29/30 query authored dichiarate,
gate 0,80), plain pari con miss diverso. MCP attivo profilo
matematica, trigger retrieval specifico. sqlite-vec/vettori non
adottati: assenti/pesanti su local-host, riattivazione solo se battono
baseline stesso gate (ADR 0014). Report
docs/65-fase45-rag-kaprekar.md. Push orchestratore post-verifica
PRIVATE e rotazione credenziale remote.

## 2026-12-22 Fase 46 llama.cpp benchmark micro-task

Benchmark a stessi pesi (qwen2.5:0.5b GGUF blob Ollama, zero
download), 8 micro-task sintetici, gate dichiarato prima.
Ollama rifiutato dal memory-guard (379,7 vs 284,3 MiB), llama.cpp
5/8 corretti e mediana warm 16,99 s/task (picco RSS 206 MB):
gate non passato, nessuna integrazione runtime, artefatto
offline riproducibile e scarto registrato (ADR 0015). Report
docs/66-fase46-llamacpp-benchmark.md. Nessun push.

## 2026-12-22 Fase 47 pulseengine Rust prototipo (D1)

Prototipo MCP stdio Rust fuori repo, 4 tool read-only, benchmark
30 run alternati contro baseline Python `fang_mcp_common`. Gate
dichiarato prima (avvio <50 ms, RSS <15 MB) superato con margine:
3,213 ms / 2,416 MB contro 85,967 ms / 12,730 MB, parita' 5/5.
Nessuna wiring/promozione automatica: decisione operator Fase 48
(ADR 0016). Report docs/67-fase47-pulseengine-rust.md. Nessun push.

## 2026-12-22 Connessioni local-host autostart (richiesta operator)

Script idempotente `scripts/fang-connessioni` + timer systemd user
(avviso desktop 30s prima, esecuzione ~1 min dopo avvio utente) +
icona desktop. Tailscale/ADB/Shizuku/tethering USB/Bluetooth/KDE
Connect senza toccare profili NM/metriche. Skill connessioni-local-host,
trigger D approval, gate L1 ask (status/dry-run allow). Report
docs/68-connessioni-local-host-autostart.md. Nessun push.

## 2026-12-22 Fase 48 revisione finale

Roadmap report 51 chiusa con revisione, nessuna eliminazione definitiva
e nessun push: registro scarti completato per Fasi 31-47+connessioni,
metriche trigger/gateway/observer misurate (proposte 50, outcome 0,
gateway ok 49/49 senza tokens/cost, observer 1 checkpoint), flag
deprecated catalogo corretti, registrazione outcome futura via
scripts/fang-proactive-outcome. Decisioni operator in docs/69:
push commit locali, pulseengine, RTK/Context7, installazioni rinviate,
edges query reali, timer legacy, legacy/skills, segreti/sudo.

## 2026-12-22 Manutenzione daily + retention programmata (decisione operator)

Manutenzione FangBridge una volta al giorno 04:30 (Persistent), solo
token gratuiti: chiavi API rimosse dai sottoprocessi, provider-health
HEAD 0 token, passi modello solo Ollama locale gia attivo o saltati.
Timer frequenti disabilitati. Retention con manifest+grazia 30 giorni,
nessuna cancellazione immediata. Self-healing ristretto a engram+idle.
Tailscale relay nyc accettato (collo lato peer/VM). Dettagli
docs/MANUTENZIONE-RETENTION.md, report 72. Push finale autorizzato operator.
