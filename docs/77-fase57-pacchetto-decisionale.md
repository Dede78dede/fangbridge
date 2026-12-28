# 77 — Fase 57: pacchetto decisionale

Data: 2026-12-22. Esecutore engineering (CodeWhale/Muse), owner/gate operator
(sessione chiusa — nessuna decisione di merito presa qui). Scope micro: sola
documentazione. Nessuna installazione, nessuna registrazione, nessun commit,
nessun push. Registro: 87 (registro madre engineering), REGISTRO-SCARTI.

## Oggetto

Chiudere la catena Sprint 50 → Fase 56 in un unico pacchetto per il gate
operator. Ogni fase ha commit locale e report dedicato (docs/70-76); qui si
mappa fatto / preparato / bloccato / decisione operator e si lascia il
pacchetto pronto, senza decidere nulla al posto del proprietario.

## 1. Fatto (commit locale, verificato)

| Fase | Commit | Esito |
|---|---|---|
| Sprint 50 | `c6ea208` | free-pool tipizzato (quota/ledger/outcome/breaker/sanitizzazione), flag off, gate mock PASS |
| Fase 51 | `fa8508d` | wiring chiavi per NOME: Context7/Groq/Cloudflare alias Neurons (alias `CLOUDFLARE_API_TOKEN`→`CLOUDFLARE_API_KEY`, `{ACCOUNT_ID}`, quota 10k Neurons/giorno, UA anti-1010), Context7 web opt-in, contract test live 4/4, audit nomi key, capability card minime statiche |
| Capability discovery | `407eb57` | package `src/fangbridge/capability`, 22 casi eval, test 14/14, ruff/mypy puliti, **gate doc86 PASS** (recall@10 1.0, schema p95 897 ms, discovery p95 0.472 ms, zero privilegiati auto), wiring runtime **NON attivato** |
| Fase 52 | `89aa301` + `860b98c` | wiring completato: manutenzione daily consuma free-pool (alias `maintenance`, data_class public, ledger runtime persistente `~/.local/state/fangbridge/free-pool-ledger.sqlite3` 0600), **`enabled=true`**, **T0 = 2026-12-23 04:30 CET**; osservazione delay **NON completata** (nessun run osservato) |
| Fase 53 | `5905213` | retrieval benchmark stadio 1 offline: FTS5+tag vs keyword overlap, recall@5/@10 1.0 entrambi, p95 FTS5 0.398 ms vs keyword 2.146 ms, RSS 28 MB; pytest 5 pass, ruff pulito |
| Fase 54 | `e8cb678` | wrapper `SearchSTT` Tavily + Groq Whisper, fail-closed, test 10 pass mock offline, ruff/mypy puliti; **smoke live NON eseguito** |
| Fase 55 | `beb6418` | low-RAM benchmark (jq 3920 KB / python-json 12016 KB, VmHWM), pytest 3 pass; **nessuna installazione** |
| Fase 56 | `a9f0817` | sandbox/monitoring: Bubblewrap primario (bwrap 0.11.1), Daytona/Grafana/Sentry solo preparazione; **nessuna registrazione** |

Commits locali non pushati: `15afa4d`, `f4c4b7e`, `c6ea208`, `fa8508d`,
`407eb57`, `89aa301`, `860b98c`, `5905213`, `e8cb678`, `beb6418`, `a9f0817`
= **11 commit** (ultimo pushato `4a5ad1e`).

## 2. Preparato (pronto, non attivato/completato)

- **Free-pool `enabled=true`** (Fase 52): attivo, primo run pianificato
  **T0 2026-12-23 04:30 CET**; osservazione delay NON completata — nessun run
  osservato, stato timer systemd utente non verificabile in ambiente headless
  (bus DBus assente). Gate delay T0+1/+3/+7/+14 invariati, rollback
  `enabled=false`.
- **Capability wiring runtime NON attivato** (gate doc86 PASS ma non cablato):
  package pronto, nessun consumatore attivo.
- **Report deterministico Fase 52 pronto** (`scripts/fang-fase52-report`,
  sola lettura, test offline 6 pass).
- **Smoke live Fase 54 NON eseguito** (solo mock offline di
  `urllib.request.urlopen`).
- **Embedding/vettori (Fase 53)** solo su carta: Voyage/Jina/sqlite-vec/ONNX
  non installati né registrati; baseline FTS5+tag già recall 1.0.

## 3. Bloccato (gate operator, non eseguito)

- **Installazioni** (Fase 55): rg/fd/msgspec/tree-sitter NON installati —
  solo installazione reversibile da repository ufficiali, gate operator.
  RTK confermato incompatibile (CPU `local-host` senza AVX, blocco Fase 31).
- **Registrazioni account/key** (Fase 54/56): Exa/Deepgram (solo se
  Tavily/Groq Whisper insufficienti), Daytona/Grafana/Sentry (solo se
  Bubblewrap/export locale insufficienti) — nessuna registrazione, gate
  operator (free, no carta, EU/Italia verificati, audit per nome).
- **zai-flash `ZAI_API_KEY`** assente dalla fonte segreti (c'è solo
  `ZHIPU_API_KEY`, diverso): provider non selezionabile, inattivo in config.
- **NVIDIA legacy** (`NVIDIA_API_KEY_LEGACY_ENV`): rotazione gate operator.
- **Pinning doc** `docs/deepseek-pinning-monitor.md` modificato **non
  committato** (working tree `M`): da committare separatamente con
  approvazione o includere consapevolmente.

## 4. Decisioni operator (pendenti — nessuna presa qui)

1. **Push 11 commit locali** su repo privato (verifica origine prima del push,
   solo con operator).
2. **Dashboard Cloudflare free**: verifica attivazione/quote.
3. **Rimozione file Desktop `DeepSeek Key`** (non toccato).
4. **Test Fase 48 3/7**: allineamento test/config vs mcp.json 3 core-lite
   (opzioni A/B/C in docs/70 §6).
5. **zai-flash `ZAI_API_KEY`**: registrare / riusare / rimuovere.
6. **NVIDIA legacy**: rotazione `NVIDIA_API_KEY_LEGACY_ENV`.
7. **Pinning doc non committato**: committare separatamente o includere.
8. **Capability wiring**: via libera al wiring runtime (gate doc86 già PASS).
9. **Embedding / installazioni / registrazioni**: Exa, Deepgram, Daytona,
   Grafana, Sentry — tutte gate, fallback primari nominati.
10. **ExampleISP intestatario**: segnalazione formale solo tramite intestatario linea.
11. **sudo / monitor / failover**: revoca sudo NOPASSWD, monitor connessione
    15m non riattivare senza operator, failover.
12. **Metriche**: revisione pianificata **2027-01-04** (outcome reali,
    gateway strumentato).
13. **Kaprekar separato**: non mescolare con FangBridge (checkpoint
    consolidato a parte).

## 5. Stato pacchetto

Pacchetto **pronto**, fermo al gate operator. Nessun commit né push eseguito in
questa fase: documentazione e registro soltanto. CHECKPOINT registrato,
LIVE finale.
