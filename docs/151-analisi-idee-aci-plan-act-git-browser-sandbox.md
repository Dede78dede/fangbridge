# 151 — Analisi idee ACI / Plan-Act / Git / Browser / Sandbox / Full-duplex / Cloud

Data: 26 dicembre 2026. Analisi soltanto, nessuna implementazione.

Limite evidenza: `local-host` irraggiungibile via SSH/Tailscale al momento
dell'analisi (connection reset, 2 tentativi). Verifica su snapshot
sanitizzato `fangbridge-team-snapshot` (sorgente d63e5ca) + stato noto
HEAD a503418 + fonti web CodeWhale 0.10.5. Claim su config locale
CodeWhale (sandbox_backend, Computer Use installato, worktree attivi)
restano da riverificare su local-host.

## Verdetto sintetico

Documento utile come mappa di pattern, ma metà delle idee esiste già in
CodeWhale nativo o FangBridge; l'altra metà è sproporzionata per
3,3 GB RAM / uso personale / token budget. Adottare 2 idee in forma
ridotta shadow/opt-in (ACI feedback, Plan gate strutturato), 1 come
proposta assistita (Git commit proposal, mai auto-commit), scartare
o rimandare il resto.

## Verifica claim principali

- CodeWhale modi: Plan (read-only) / Work / Operate nativi, permessi
  Ask/Accept Edits/Auto-Review/Full Access. Plan/Act Cline quindi
  in gran parte già presente: manca solo piano strutturato editabile
  con gate esplicito riusabile da FangBridge.
- Hook message_submit/tool_call_before: reali e già usati da
  FangBridge (discover/shortlist/budget/gate L1 fail-open dichiarato).
  Non sono hard-stop TUI: enforce Plan/Act via hook è steering, non
  confine. Il confine vero è Plan mode nativo + policy.
- Worktree: CodeWhale 0.10.5 ha /worktree lifecycle e subagent con
  worktree proprio. Branch-per-task già coperto nativamente.
- Web search/fetch: nativi. Computer Use: plugin opzionale, su macOS
  dichiarato off finché review; su Linux local-host non verificato, CDP
  Chromium non dimostrato. Browser già coperto da playwright-public
  opt-in FangBridge (419 MB PSS picco, allowlist, no login/cookie).
- sandbox_backend=opensandbox: esiste in docs CodeWhale (none/
  opensandbox, sandbox_url/api_key) per comandi shell; Linux nativo
  Landlock/seccomp/bwrap opzionale. Non verificato attivo su local-host.
- Runtime API: app-server --http locale + codewhale web loopback già
  usati dal launcher FangBridge. Cloud hosting è estensione, non base.
- ACI SWE-agent: valore dimostrato non nei nomi comandi ma in
  feedback limitato (search cap50, viewer100 righe), edit con lint
  guard e rifiuto con diff, history collapsing. Rinominare tool
  esistenti via skill non replica questi meccanismi.

## Valutazione per idea

### 1. ACI stile SWE-agent — ADOTTARE RIDOTTO shadow
Pro: feedback conciso riduce token/errori; lint-guard edit previene
rotture; search cap evita dump. Contro: skill alias open_file→read
aggiunge schema/indirezione senza guardrail; duplicazione tool
nativi già strutturati (read/edit/bash). Criticità: vero ACI richiede
hook/tool wrapper con rifiuto edit, non skill testuale.
Forma FangBridge: wrapper CLI opt-in `fang-aci view|search|edit-check`
one-shot lazy: view max100 righe, search max50, edit-check
syntax/lint su copia prima di applicare. Shadow, A/B token/errori.
RAM trascurabile, token potenzialmente -.

### 2. Plan/Act visuale Cline — ADOTTARE RIDOTTO opt-in
Pro: piano editabile + ok esplicito allinea metodo operator
(analisi→decisione→implementazione); riusa Plan nativo, skeleton
deterministico Fase142, checklist. Contro: gate hook fail-open non
enforce; doppio stato piano se fuori sessione. Forma: skill/prompt
piano strutturato JSON/md in Downloads, sezioni obbligatorie,
validate, operator approva, poi Work/Operate. Nessun nuovo daemon/UI.

### 3. Git spinta Aider — SOLO PROPOSTA ASSISTITA
Pro: commit message generato, branch/worktree nativi, receipts/undo
CodeWhale. Contro critico: auto-commit viola gate operator e regola
commit per fase verificata; rischio committare pinning/segreti/dirty
misti; merge assistito automatico pericoloso su master personale.
Forma: hook/CLI fine task che propone diff stat + messaggio +
checklist (test/leak/pinning esclusa), operator conferma commit/push
separati. Mai auto-commit, mai auto-merge.

### 4. Browser integrata — GIÀ COPERTA, non estendere ora
Playwright-public opt-in allowlist/no-login è la forma corretta per
RAM/sicurezza. Computer Use CDP generico: superficie enorme
(sessioni loggate, cookie, form submit), RAM Chrome, prompt
injection web. Skill scenari form/tabella solo PUBLIC, allowlist,
no submit senza gate operator, via playwright esistente. Scartare
browser tool prima classe residente.

### 5. Sandbox container intero agente OpenHands — SCARTARE ora
Docker/VM su N4200/3,3GB: RAM/CPU/disco, duplicazione
Landlock/bwrap/systemd scope/RAM manager già presenti, deployment
personale ~/.deepseek si romperebbe (lezione P2). OpenSandbox
remoto aggiunge rete/credenziali/costo. Forma corretta già in atto:
sandbox shell nativa + executor systemd MemoryMax + profili quota.
Rivalutare solo task PUBLIC non fidati ricorrenti misurati.

### 6. Full-duplex computer use MiniSkydive — SCARTARE
Event-driven continuo = daemon residente, screenshot/stream token,
RAM, superficie sicurezza desktop intero. Nessun bisogno nominato
operator; turn-based con receipts è più auditabile. Pattern da tenere:
percezione/azione decoupled solo come idea per outcome async già
coperta da hook/ledger.

### 7. Sessioni cloud / Agent Canvas — RIMANDARE
Launcher web loopback + dashboard read-only già coprono monitoraggio
locale. Hosting runtime remoto: auth, segreti, rete domestica
condivisa, costi, contro locale-first e CodeWhale libero sotto
controllo operator. Workrooms native da osservare quando mature.
Forma futura eventuale: accesso Tailscale-only read-only, mai LAN/
pubblico, gate operator.

## Priorità esperimenti minimi

E1 ACI wrapper shadow: 3 task reali A/B vs tool nativi, misura
token miss/output, errori edit, turni. Gate: beneficio ≥20% o
errori -; rollback rimozione CLI/catalogo.
E2 Plan strutturato opt-in: 3 sessioni operator, misura modifiche
piano/tempo approvazione/deriva implementazione.
E3 Git proposal: solo proposta, misura accettazione messaggio/
checklist, zero auto-commit.
Nessun esperimento browser/sandbox/cloud/full-duplex senza bisogno
nominato e misura RAM/token preventiva.

## Duplicazioni da evitare

Skill alias ACI, secondo stato piano, auto-commit, browser
residente, Docker runtime, daemon full-duplex, UI cloud: tutti
duplicano nativo/FangBridge o violano gate/RAM/token.
