# Fase257 — Kaggle analisi gated + Freebuff scartata

Data: 2026-12-29. Analisi documentale, nessuna registrazione, nessun
token, nessuna installazione, nessuna chiamata autenticata. Su local-host
verificato: CLI `kaggle` assente, `kagglehub` non importabile,
`~/.kaggle` assente, RAM totale 3.420 MB, disco libero 44 GB.
Batch D sentinel/code_agent, pinning e `browseruse_sandbox.py`
restano fuori da questa fase.

## Verdetto

- **Kaggle: OBSERVE, candidato shadow gated.** Valore reale ma
  condizionale: compute remoto (GPU T4 x2, 29 GB RAM di sessione)
  e catalogo dataset/modelli che local-host (3,3 GiB) non può offrire.
  Nessun workload FangBridge attuale dimostrato richiede GPU:
  lavoro simbolico/musicale CPU e LLM via API. Integrazione solo
  dopo gate operator con caso d'uso nominato; mai INTERNAL/SECRET
  verso Kaggle, in nessuna superficie.
- **Freebuff: SCARTATA** come componente/provider (REGISTRO-SCARTI).
- **Server MCP terzi Kaggle: non adottati** (sotto).

## Superfici Kaggle valutate

### kagglehub (libreria Python ufficiale, Apache-2.0)

Download/upload di dataset, modelli, dati competition e output
notebook; integrazione nativa nei notebook Kaggle. Auth necessaria
solo per risorse private o pubbliche con consenso; token via env
`KAGGLE_API_TOKEN`, file `~/.kaggle/access_token` o legacy
`kaggle.json`. Rischi locali: cache su disco senza cap dichiarato
(44 GB liberi su local-host: serve cap dimensione pre-download e
retention), upload = egress/write verso cloud terzo. Utile come
one-shot isolato in venv dedicato, non residente, non nel core.

### CLI/SDK ufficiale (`kaggle`)

Gruppi competitions/datasets/kernels/models/config/auth: list,
download, create, version, delete, submit, `kernels push` (upload +
esecuzione remota), status, output. È la superficie più completa e
più pericolosa: delete dataset/modelli/kernel, submit competition
(consuma submission giornaliere), push kernel = esecuzione di
codice arbitrario remoto con flag internet/GPU/TPU e visibilità.
Mai esposta grezza a un agente: solo wrapper allowlist argv fissi
(pattern lazy-executor), write/delete/submit dietro gate operator
per-operazione.

### MCP ufficiale remoto (`https://www.kaggle.com/mcp`)

Zero RAM/installazione locale: è il candidato shadow migliore.
Auth OAuth 2.0 (tool `authorize` o discovery del client) oppure
token personale KGAT in header Bearer — quest'ultimo finirebbe in
config client: vietato in repo/argv, solo iniezione processo da
fonte segreti 600. Tool documentati circa 76 (conteggio da probe
terzo 2026-11, da riverificare a `tools/list`): ricerca/lettura
dataset, modelli, notebook, competition, benchmark, ma anche
`save_notebook` (salva ed esegue, campi `is_private`,
`enable_internet`, machine shape), creazione dataset/modelli,
submit, `delete_old_versions`. Schema completo = costo token
incompatibile con core-lite: ammesso solo dietro broker con
allowlist read-only PUBLIC (search/get/list, max 5-8 tool) e misura
schema prima/dopo. Scope OAuth MCP riportato da discovery terza
come `resources.admin:*`: granularità read-only non dimostrata,
a differenza degli scope API (`datasets.viewer`, `kernels.viewer`,
ecc., access token 3 ore). Finché lo scope resta admin, il filtro
tool lato broker è l'unico confine: fail-closed obbligatorio.

### `kaggle-mcp-server` (PyPI, terzi)

Versioni/conteggi incoerenti tra listing (21-51 tool Galaxy-Dawn,
96 tool tripathysagar inattivo), stdio locale residente con RAM
non misurata, token account completo, tool write/submit/upload/
delete, duplica MCP ufficiale senza vantaggio dimostrato.
**SCARTATO componente.**

### `timsch11/kaggle-mcp` (terzo)

Leggero dichiarato (3 dipendenze runtime, REST diretto, niente
CLI/SDK), attenzione sicurezza dichiarata (credenziali in memoria,
solo verso API Kaggle, test su API fake). Resta però: maintainer
singolo non auditato, tool write/run/submit/publish, trasporto
HTTP con opzione token-in-path (chi ha URL ha accesso) da tenere
spenta. **OBSERVE come riferimento pattern, componente non
adottato** finché esiste MCP ufficiale.

## Exec/shell GPU remoto

Un kernel script Kaggle è esecuzione arbitraria remota
shell-equivalente: codice PUBLIC soltanto, `is_private=true`
obbligatorio ma privato non è cifrato (cloud Google/Kaggle =
disclosure esterna), internet off di default, nessun segreto nel
notebook (output/log versionati), output trattato come untrusted.
Quota documentata: GPU T4 x2 (2x16 GB riportati), 4 core, 29 GB
RAM, sessione max 12 h CPU/GPU (9 h TPU), 20 GB `/kaggle/working`,
quota GPU settimanale 30 ore o più secondo domanda/risorse;
verifica telefono per GPU/internet riportata da terzi, non trovata
nelle docs ufficiali lette. Idle interattivo 20 minuti dichiarato.
Serve ledger quota locale con cap per run e timeout duro doppio
(push + script), come per i provider free-pool.

## ToS, licenze, sicurezza token

- Rate limit API dinamico (429: pausa/backoff, niente retry loop).
- Un account per persona; niente multi-account per quota.
- Licenze dataset per-dataset (CC0, CC-BY, varianti NC/SA/ND, GPL,
  Other, Unknown): "pubblico" non significa riusabile; etichetta
  uploader non garantisce provenance. Regola: license check +
  fonte originale prima di download/uso; Unknown = nessun permesso.
  Dati competition: regole specifiche da accettare in browser.
  Modelli: licenza propria, a volte consenso preventivo.
- Token personale KGAT: nessuno scope documentato = account
  completo (read/write/delete/submit). Legacy `kaggle.json`:
  nessuna scadenza documentata. OAuth API: scope granulari e
  access token 3 ore, ma registrazione client da concordare con
  Kaggle per app terze. Custodia: solo fonte segreti 600 fuori
  repo, iniezione env processo, mai argv/config/log/contesto
  modello; revoca/rotazione da Settings API.
- Tool distruttivi (delete, submit, publish, flip `is_private`,
  `delete_old_versions`): deny di default nel broker, gate operator
  per operazione, mai in shadow autonomo.

## Integrazione proposta (solo dopo gate)

1. **G0 operator**: account esistente o registrazione sua, verifica
   telefono se richiesta, token creato da lui e consegnato per
   file, caso d'uso GPU/dataset nominato.
2. **G1 shadow read-only PUBLIC**: MCP ufficiale via broker,
   allowlist search/get/list, misura schema token e outcome;
   nessun token se la lettura anonima basta.
3. **G2 one-shot locale**: kagglehub/CLI in venv isolato, download
   singolo con cap byte, license check registrato, retention cache.
4. **G3 GPU PUBLIC**: kernel script sintetico/pubblico, internet
   off, privato, timeout+ledger quota, output untrusted; mai
   INTERNAL/SECRET, mai segreti nel kernel.
Promozione solo con outcome reali e gate operator, come ogni shadow.

## Freebuff — motivo scarto

Privacy/ToS ufficiali efficaci 2026-12-26: advertising
personalizzata da Prompt and Project Data, review automatica di
file config/docs del progetto senza prompt separato, segnali
typing/pointer e testo digitato prima dell'invio; alcuni modelli
raccolgono prompt/code/agent trace per training e Freebuff può
condividere/licenziare/vendere quei dati, in alcune regioni o via
VPN/proxy sono gli unici modelli offerti. ToS: vietati wrapper,
script, custom client, headless e agenti autonomi senza permesso
scritto; umano presente per tutta la sessione. Agente desktop/CLI
con permessi dell'account dispositivo, accesso env/file anche
fuori progetto; repo GitHub connessi soggetti a Codebase
Evaluation. Duplica CodeWhale come secondo agente coding.
Incompatibile con classi dato FangBridge e con uso headless/
wrapper: **SCARTATA**. Riattivazione solo con permesso scritto
API + contratto no-training/no-ads verificato + gate operator;
uso manuale personale fuori FangBridge resta scelta di operator,
non integrazione.

## Fonti (lette 2026-12-29)

- Kaggle docs API/MCP/notebooks: kaggle.com/docs/api,
  kaggle.com/docs/mcp, kaggle.com/docs/notebooks
- Kaggle kagglehub README (GitHub Kaggle/kagglehub, Apache-2.0)
- Listing PyPI/Glama/LobeHub per kaggle-mcp-server e
  timsch11/kaggle-mcp (dichiarazioni terze, non verificate live)
- Freebuff privacy policy e ToS ufficiali, efficaci 2026-12-26
