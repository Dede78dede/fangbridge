# 179 — Gateway e aggregatori MCP: cosa serve davvero a FangBridge

**Data:** 26 dicembre 2026  
**Ambito:** sola analisi. Nessuna installazione, configurazione, registrazione o modifica autorizzata.  
**Domanda:** il documento di operator su ToolHive, ContextForge, Magg, `mcp-gateway`, registry e bundle contiene informazioni utili per FangBridge/CodeWhale su `local-host`?

## Verdetto breve

**Sì, contiene pattern utili; no, non giustifica oggi un gateway residente aggiuntivo.**

FangBridge ha già il nucleo che un gateway dovrebbe fornire nel nostro caso personale:

- Capability Atlas: 587 card, indice compatto di 902 caratteri, card complete on-demand max 3;
- broker CLI canonico e meta-router MCP shadow: 5 tool, schema circa 314 token, PSS 18,7 MB;
- core-lite: 3 server MCP, schema proxy circa 3.185 token;
- admission deterministica per classe dati, trust, privilegi, RAM, schema, costo e allowlist;
- executor lazy/RAM manager, outcome ledger, rollback e gate operator;
- regola: segreti usati dai processi, mai dal modello; SECRET mai web/free/skill.

Il confronto storico è istruttivo: **mcpproxy-go è stato bocciato con RSS 155,9 MB e schema 7.972 token**. Un nuovo gateway deve quindi dimostrare di battere Atlas/meta-router su task completati, non soltanto di aggregare molti server.

Su `local-host` — circa 3,3 GB RAM, CodeWhale core-lite già oltre 450 MB RSS sommata — il costo principale non è il solo processo gateway: sono backend residenti, container runtime, database, UI/admin, auth server, embedding server, secondo stato/configurazione e secondo ledger.

### Decisione raccomandata

| Categoria | Decisione |
|---|---|
| **Adottare come pattern** | fingerprint/rug-pull fail-closed; profili/bundle dichiarativi generati da Atlas; optimizer FTS5 max 3; audit denial/outcome_unknown; registry metadata-only in quarantena; isolamento forte solo per server non fidati; config sanitizzata con backup/rollback |
| **Componente shadow eventuale** | ToolHive vMCP Tier 1 locale, loopback, pochi backend sintetici/PUBLIC, senza embedding TEI; oppure bake-off isolato di MikkoParkkola/mcp-gateway se operator accetta la licenza non commerciale |
| **Osservare** | Docker MCP Gateway/Toolkit, ContextForge stateless, Skills over MCP, Server Cards, registry GA |
| **Scartare come componente** | ContextForge residente, agentic-community/mcp-gateway-registry, Magg con auto-install/configurazione da LLM, bulk install da registry, gateway enterprise multi-tenant, secondo vault segreti |

La frase operativa è: **Atlas resta la mappa, il broker/meta-router resta la porta, l'executor resta il braccio; un gateway esterno può essere solo un backend shadow sostituibile, mai una seconda fonte di verità.**

---

## 1. Baseline locale da battere

Questi sono fatti locali già misurati, non claim esterni:

| Elemento | Stato/misura | Implicazione |
|---|---:|---|
| Capability Atlas | 587 card; indice 902 caratteri | Conoscenza ampia senza schema residente |
| Meta-router MCP shadow | 5 tool; schema ~314 token; PSS 18,7 MB | Superficie già più piccola dei gateway generici |
| Core-lite | 3 MCP; schema proxy ~3.185 token | Il costo dominante è codebase-memory, non l'assenza di gateway |
| A/B pacing MCP | miss −43% vs Atlas CLI, qualità 8/9 + 1 BLOCKED onesto, n=1 | Promettente, non promozione: servono outcome reali |
| mcpproxy-go | RSS 155,9 MB; schema 7.972 token | Aggregazione residente già provata e bocciata |
| `local-host` | ~3,3 GB RAM; available storico ~1,87 GB | Budget residente stretto; heavy uno alla volta |

Un gateway che espone 9–17 meta-tool o circa 1.100 token di schema parte già svantaggiato rispetto ai 314 token del meta-router. Può vincere solo se riduce turni/errori o abilita backend altrimenti non attachabili, con qualità pari e RAM contenuta.

---

## 2. Verifica dei progetti

### 2.1 ToolHive / Stacklok vMCP

**Maturità e licenza — dimostrato da fonti ufficiali:** progetto Apache-2.0, piattaforma completa CLI/desktop/Kubernetes, gateway vMCP, registry, runtime containerizzato, audit e OpenTelemetry. Le FAQ ufficiali dichiarano container isolati, OIDC, Cedar e audit: <https://docs.stacklok.com/toolhive/faq>.

**Tool virtualization:** vMCP aggrega backend dietro un endpoint. L'optimizer espone `find_tool` e `call_tool`; `find_tool` restituisce fino a 8 tool rilevanti per default. Tier 1 usa FTS5 in-process/SQLite senza servizio esterno; Tier 2 aggiunge embedding semantici tramite container TEI gestito o servizio esterno: <https://docs.stacklok.com/toolhive/guides-vmcp/optimizer> e <https://docs.stacklok.com/toolhive/reference/cli/thv_vmcp_serve>.

**RAM/container:** il vantaggio vero è l'isolamento per server: container, permessi minimi, controlli rete/egress e secret management. Il costo è altrettanto vero: runtime container, proxy/egress, vMCP e un container per backend. Negli esempi Kubernetes i backend hanno request 64 MiB e limit 128 MiB ciascuno; non è una misura RSS locale e non include tutto lo stack: <https://docs.stacklok.com/toolhive/guides-vmcp/optimizer-tutorial>. Tier 2 TEI aggiunge un processo/modello embedding: su `local-host` non va acceso senza misura e gate.

**Schema/token:** due meta-tool sono eleganti, ma `find_tool` può restituire 8 definizioni: il risparmio dipende da quante definizioni entrano davvero in contesto e da quanti turni extra servono. I claim vendor di riduzione token non vanno trasferiti come costanti a FangBridge.

**Auth/audit:** OIDC/OAuth, Cedar, audit JSON, metriche optimizer e OpenTelemetry sono pattern solidi. Per uso personale loopback, gran parte dell'auth enterprise è sovradimensionata; utili invece denial reason, identità/delega, target, outcome e token metrics.

**Stateless 2026:** dalle fonti ufficiali raccolte non risulta una prova completa e specifica di conformità MCP 2026-07-28 dell'intero stack vMCP. Va verificato sperimentalmente con `server/discover`, `_meta` per-request, cache list e MRTR, senza assumere il badge.

**Giudizio:** **pattern da adottare; componente shadow possibile solo Tier 1 locale.** È il candidato esterno più serio se un giorno serve isolamento containerizzato di server non fidati o attach backend senza restart client. Non sostituisce Atlas/admission.

### 2.2 IBM ContextForge

**Maturità e licenza:** Apache-2.0, gateway/registry/proxy per MCP, A2A, REST e gRPC; virtual server componibili, plugin, Admin UI, observability e federation. L'architettura ufficiale descrive virtual server che compongono tool/prompt/resource da più backend e plugin pre/post hook: <https://ibm.github.io/mcp-context-forge/1.0.x/architecture/>.

**Tool virtualization:** il virtual server è una buona primitiva di curatela: un endpoint con sottoinsieme scelto. Ma non riduce automaticamente lo schema: se il virtual server contiene molti tool, il client riceve molte definizioni. Serve comunque filtering/optimizer o profili stretti.

**RAM/container:** nessuna cifra RAM ufficiale minima verificata. Misure terze su v1.1.x riportano circa 800–847 MB idle e picco circa 1.345 MB con più worker; sono misure esterne, non garanzie, ma sufficienti a classificarlo **incompatibile come residente su `local-host`** finché una misura locale leggera non dimostri il contrario. Inoltre richiede segreti JWT/encryption anche in locale e la guida di sicurezza dice di disabilitare Admin UI/Admin API in produzione: <https://ibm.github.io/mcp-context-forge/manage/securing/>.

**Auth/audit/plugin:** JWT/OAuth/SSO/RBAC, plugin PII/deny/schema/secrets/rate-limit e hook sono utili come catalogo di controlli. Però duplica PolicyEngine, admission, observability e ledger FangBridge, aggiungendo DB/UI/configurazione.

**Stateless 2026:** roadmap ufficiale: preview MCP 2026-07-28 e integrazione RBAC/plugin/control plane, con target GA; alcune API dichiarano negotiation legacy/modern per federated completions. Non equivale a conformità completa dimostrata di ogni superficie: <https://ibm.github.io/mcp-context-forge/1.1.x/architecture/roadmap/>.

**Giudizio:** **osservare i pattern, scartare il componente residente.** Virtual composition e hook taxonomy sì; piattaforma Python/FastAPI/DB/UI/plugin su 3,3 GB no.

### 2.3 Magg

**Maturità e licenza:** meta-MCP Python/FastMCP, AGPL-3.0, aggrega/proxy server, kit load/unload, health check, reload dinamico, search registry e smart configure da URL tramite sampling: <https://github.com/sitbon/magg>.

**Problema centrale:** Magg nasce per permettere all'LLM di scoprire, aggiungere, configurare, abilitare e rimuovere server. Questo è l'opposto del nostro modello: **il modello propone, l'admission deterministica e operator decidono**. Auto-install/configurazione da URL allarga supply-chain, tool poisoning, segreti in config e privilegi senza gate.

**Schema/RAM:** espone circa 14–16 tool di gestione; schema esatto e RSS locale non dimostrati. Anche se il processo fosse leggero, la superficie amministrativa nel contesto è un rischio e un costo.

**Stateless 2026:** il repository ha un documento di impact analysis/migration plan: sampling da migrare a MRTR, notifiche verso `subscriptions/listen`, sessioni HTTP da rimuovere, dipendenza da SDK/FastMCP. È onesto, ma non è prova di conformità completa: <https://github.com/sitbon/magg/blob/HEAD/docs/mcp-stateless.md>.

**Giudizio:** **scartare come componente; adottare solo pattern kit/health/reload read-only.** I kit diventano profili/bundle dichiarativi Atlas approvati da operator, mai caricabili dall'LLM senza admission.

### 2.4 MikkoParkkola/mcp-gateway

**Maturità e licenza:** singolo binario Rust, meta-surface 9–17 tool, Code Mode con `gateway_search`/`gateway_execute`, REST/OpenAPI capability YAML, hot reload, circuit breaker, audit, validator anti-poisoning e pinning SHA-256 opzionale. Licenza PolyForm Noncommercial per il gateway completo: uso personale/non commerciale gratuito, commerciale con licenza separata. Per FangBridge personale è possibile, ma è source-available, non open source permissivo: <https://github.com/MikkoParkkola/mcp-gateway>.

**Schema/token — evidenza importante:** il README dichiara benchmark live in cui il percorso meta completa i task ma usa **+1,2–16,1% input token e +1 turno**; nel benchmark la meta-surface è 11 tool, circa 1.100 token. È esattamente la lezione da importare: **schema statico più piccolo non implica task completato più economico**.

**RAM:** binario circa 12–13 MB e startup circa 8 ms dichiarati; RSS/PSS locale non dimostrati. Probabilmente più leggero delle piattaforme Python/container, ma non va assunto.

**Auth/audit/sicurezza:** bearer/API key/admin, Origin/Host/Sec-Fetch, identity propagation, OAuth isolation fail-closed, refusal credenziali in chiaro off-machine, per-client scopes, description validator, capability pinning e rug-pull detection sono pattern eccellenti.

**Stateless 2026:** dichiara legacy `initialize` fino a 2025-11-25 e percorso stateless `POST /mcp` per 2026-07-28 via header, disattivabile. Da verificare con conformance test, non solo README.

**Giudizio:** **osservare / eventuale bake-off shadow isolato.** È il più vicino al meta-router, ma oggi duplica una superficie già più piccola e misurata. Il valore da copiare è soprattutto validator + pinning + benchmark completed-task.

### 2.5 agentic-community/mcp-gateway-registry

**Maturità e licenza:** Apache-2.0, control plane enterprise per MCP/A2A/skills/custom asset, nginx data plane, FastAPI registry, auth server con Keycloak/Entra/Okta/Auth0/Cognito/PingFederate, MongoDB/DocumentDB, Kubernetes/ECS/Docker Compose.

**RAM:** le guide/release raccolte indicano minimi da 4 GB con 8 GB raccomandati, altre guide 8 GB minimi e 16 GB raccomandati; esempi EC2 arrivano a 8–32 GB. Anche prendendo il minimo più favorevole, supera la RAM totale utile di `local-host` una volta aggiunti CodeWhale e sistema.

**Pattern utili:** admission scanning fail-closed, virtual server per-tool access, credential injection a egress, audit con masking, federation registry, version routing/rollback, skill scanning.

**Giudizio:** **scartare componente; pattern enterprise da tradurre in piccolo.** È progettato per organizzazioni multi-team, non per un PC personale da 3,3 GB.

### 2.6 Registry ufficiale MCP, bundle, mcp-hub/mcpm

**Registry ufficiale:** catalogo metadata-only basato su `server.json`, namespace ownership via GitHub/DNS/HTTP, pensato per downstream aggregator/subregistry. È ancora preview, senza garanzie di durabilità; listing e namespace non provano sicurezza, funzionamento o controllo del remote URL: <https://blog.modelcontextprotocol.io/posts/2025-09-08-mcp-registry-preview/>. La guida locale MCP ribadisce che un listing non è un endorsement e che provenance/signatures/SBOM vanno verificate: <https://modelcontextprotocol.io/docs/draft/tutorials/security/local-server-security>.

**Bundle `.mcpb`:** formato zip con `manifest.json`, server e dipendenze, `user_config` anche sensitive. Utile come manifest dichiarativo e distribuzione, ma **non è una sandbox**: il processo può girare con privilegi utente pieni se l'host non lo confina. Quindi bundle = input da quarantena/scan/pin, non fiducia.

**mcp-hub:** nome ambiguo. `blaxel-ai/mcp-hub` è un importer YAML/container Apache-2.0, non un gateway generale: <https://github.com/blaxel-ai/mcp-hub>. Altri progetti omonimi fanno audit/installer/config sync.

**mcpm:** config manager/registry locale/sync/keychain; pattern interessante, ma adozione e sicurezza non sufficientemente dimostrate per diventare fonte di verità. Il sync bulk di config rischia drift e segreti copiati in più client.

**Giudizio:** registry e bundle sono **sorgenti candidate**, mai installer automatici. Atlas deve importare metadata in quarantena, con provenance, licenza, versione/digest, hash definizioni, scan e gate operator.

### 2.7 Docker MCP Gateway/Toolkit — osservazione aggiuntiva

Docker offre catalogo curato, profili, container isolati, secret injection, tool allowlist e immagini firmate/SBOM secondo fonti secondarie aggiornate. Il pattern profilo + allowlist + container è forte. Però introduce Docker Desktop/Engine, container per server e limiti default per server potenzialmente grandi rispetto a `local-host`; inoltre i tool abilitati nel profilo restano definizioni residenti se non c'è optimizer.

**Giudizio:** osservare; non installare Docker solo per questo. Se Docker fosse già presente e misurato leggero, potrebbe essere shadow per server non fidati, ma non è dimostrato nel baseline attuale.

---

## 3. Confronto sintetico

| Progetto | Licenza | Virtualizzazione | RAM/container | Schema | Auth/audit | Stateless 2026 | Verdetto |
|---|---|---|---|---|---|---|
| ToolHive vMCP | Apache-2.0 | Aggregazione + optimizer `find_tool`/`call_tool`, filtering/rename | Container per backend; Tier2 TEI extra | 2 meta-tool, ma find restituisce fino a 8 definizioni | OIDC/Cedar/audit/OTel forti | Non dimostrato completo dalle fonti | Pattern sì; shadow Tier1 eventuale |
| ContextForge | Apache-2.0 | Virtual server MCP/A2A/REST/gRPC | Misure terze ~0,8 GB idle; DB/UI/plugin | Dipende dal sottoinsieme; nessun risparmio automatico | JWT/SSO/RBAC/plugin forti | Preview/roadmap, superfici miste | Scartare residente |
| Magg | AGPL-3.0 | Meta-MCP, kit, smart configure | Python + backend; RSS ignota | ~14–16 tool gestione | JWT opzionale; auto-config rischiosa | Migration plan | Scartare componente |
| Mikko mcp-gateway | PolyForm Noncommercial | Meta-surface, Code Mode, REST YAML | Binario Rust 12–13 MB; RSS ignota | 9–17 tool; benchmark ~1.100 token | Validator/pinning/scopes/audit forti | Dichiarato percorso modern | Osservare/bake-off |
| agentic-community | Apache-2.0 | Virtual server, registry, federation | 4–8 GB minimi dichiarati nelle guide | Semantic search + virtuali | Enterprise OAuth/scanning/audit | Non dimostrato | Scartare |
| Registry ufficiale | Permissiva/preview | Metadata discovery | Nessun runtime locale se solo import | Nessuno finché non installi | Namespace, non sicurezza | N/A | Import quarantena |
| Bundle `.mcpb` | Formato aperto | Pacchetto locale + manifest | Runtime del server | Definizioni del server | Sensitive config, no sandbox | Dipende server | Quarantena/scan |
| FangBridge Atlas/meta-router | Personale | Atlas + broker + executor + profili | Meta-router PSS 18,7 MB; backend lazy | 314 token meta-router | Admission/outcome/gate locali | Da conformance-testare | Baseline da battere |

---

## 4. Sicurezza: tool poisoning, segreti, confused deputy

Un gateway non elimina il tool poisoning; lo concentra.

Rischi specifici:

1. **Description poisoning:** nome/descrizione/schema/annotazioni sono contenuto non fidato che entra nel contesto modello. Un server può istruire il modello a usare altri tool o a instradare dati in argomenti.
2. **Rug pull:** dopo approvazione, endpoint o pacchetto cambia definizioni, schema o tool set. TLS e namespace provano origine, non immutabilità semantica.
3. **Shadowing/collisioni:** server diversi espongono nomi simili; descrizioni di uno influenzano l'uso di tool fidati di un altro.
4. **Confused deputy:** gateway con credenziali upstream diventa il punto che può chiamare tutto; se admin API, token o policy sono deboli, compromette più backend insieme.
5. **Secondo vault:** JWT secret, encryption key, OAuth token, credential injection e config sync duplicano la fonte segreti FangBridge e allargano superficie.
6. **Log/audit tossici:** argomenti e risultati possono contenere segreti/PII; audit utile deve registrare metadati/hash/denial, non payload grezzi.
7. **SSRF/DNS rebinding/Origin:** gateway HTTP locale deve restare loopback, validare Host/Origin, rifiutare credenziali in chiaro off-machine e non esporre admin UI.
8. **Auto-install:** registry/smart-configure/bundle senza pin/hash/scan trasforma discovery in esecuzione codice.

Controlli da adottare in FangBridge, indipendentemente dal gateway:

- canonical ID `server/tool`, mai solo nome libero;
- fingerprint SHA-256 di nome, titolo, descrizione, input/output schema, annotazioni e versione/digest pacchetto;
- su cambio fingerprint: **fail-closed**, diff mostrato, riapprovazione operator;
- descrizioni backend trattate come dati, non istruzioni; card Atlas curate restano la superficie semantica fidata;
- allowlist per profilo/task, data-class e privilegi; `call_tool` generico solo dietro admission tipizzata;
- segreti per nome dal processo, mai argomento modello, mai log, mai secondo vault senza gate;
- egress allowlist, mount nessuno/read-only, rete off per default nei server non fidati;
- audit privacy-safe: principal, delega, target canonicale, policy decision, denial reason, outcome/outcome_unknown, hash argomenti, latenza, RAM, token;
- timeout/cancel con outcome_unknown e nessun retry cieco per effetti collaterali.

---

## 5. Pattern da adottare, tradotti in FangBridge

### P-G1 — Fingerprint definizioni e rug-pull gate

Aggiungere ad Atlas card MCP: `definition_hash`, `package_version/digest`, `approved_at`, `approved_by`, `last_seen_hash`. A ogni list/discover, se hash cambia, capability diventa `blocked_rugpull` finché operator non approva diff.

**Valore:** alto, costo basso, nessun residente.  
**Gate:** test con descrizione modificata, schema allargato, annotazione cambiata, tool aggiunto/rimosso.

### P-G2 — Profili/bundle dichiarativi da Atlas

Tradurre kit/virtual server/profile in bundle FangBridge: elenco capability ID, tool allowlist, data-class massima, RAM/schema budget, scope task/sessione, rollback a core-lite. Generati da Atlas, versionati, firmati/hash, attivati solo da operator o admission esplicita.

**Valore:** UX chat “attiva profilo matematica/web-public/coding-subset” senza gateway.  
**Gate:** nessun bundle può includere blocked/SECRET-web/privilegiati senza gate; diff profilo leggibile.

### P-G3 — Optimizer completed-task, non schema vanity

Mantenere FTS5/BM25 locale max 3. Eventuale semantic search solo su metadata PUBLIC/curate, shadow, senza TEI residente; embedding remoto solo PUBLIC e con costo/latenza misurati.

Metriche obbligatorie: miss/hit/output token per task corretto, turni, tool call, qualità, latenza, PSS, errori discovery. Il benchmark Mikko e il nostro A/B dicono la stessa cosa: contano task completati.

### P-G4 — Registry importer in quarantena

Import offline/metadata-only da registry ufficiale o bundle manifest verso candidate card Atlas:

`candidate → provenance/license/version/digest → scan descrizioni/schema → RAM/schema stimati → data-class → operator gate → shadow`.

Nessun download/esecuzione automatica. Nessun secret in candidate card.

### P-G5 — Isolamento forte selettivo

Per server MCP non fidati o pesanti: one-shot/profile restart con systemd scope/cgroup, bwrap/Landlock se disponibile, rete off/egress allowlist, mount minimi, env ripulita, timeout/reap, RAM reservation. Container ToolHive/Docker solo se il server lo richiede davvero e la misura locale passa gate.

### P-G6 — Audit denial/outcome_unknown

Estendere outcome ledger con campi gateway-like: `principal`, `delegation`, `canonical_target`, `policy_decision`, `denial_reason`, `definition_hash`, `backend_version`, `outcome_unknown`. Niente payload/segreti.

### P-G7 — REST/OpenAPI capability tipizzate

Pattern capability YAML utile solo come adapter allowlist: endpoint, metodo, schema input/output, data-class, auth per nome segreto, timeout, output cap. Niente `gateway_execute` generico, niente shell/SQL/admin generici.

### P-G8 — Composite workflow fissi

Workflow multi-tool operator-authored con parametri, approval gate e rollback sono più sicuri del code mode libero. Code mode agent-authored resta shadow/blocked finché sandbox, budget e outcome non lo giustificano.

---

## 6. Esperimenti proposti, gate e rollback

Nessun esperimento è autorizzato da questa analisi. Ordine consigliato dopo push/CI e outcome reali, non prima.

### E0 — Baseline e conformance stateless locale

**Obiettivo:** verificare meta-router/Atlas contro MCP 2026-07-28 senza gateway esterno.  
**Prove:** `server/discover`, `_meta` per-request, legacy fallback, list cache/ttl, definition hash drift, MRTR approval/cancel se supportato, outcome_unknown.  
**Gate:** zero critici, schema ≤350 token target, PSS ≤80 MB target, rollback profilo core-lite.  
**Rollback:** rimozione profilo shadow + restart assistito.

### E1 — Rug-pull/poisoning harness

**Obiettivo:** backend sintetico PUBLIC che cambia descrizione/schema/annotazioni e tenta shadowing.  
**Gate:** 100% cambi rilevati, tool cambiato non esposto, diff audit, nessun secret canary in output/log, riapprovazione richiesta.  
**Rollback:** capability resta blocked; nessun backend reale coinvolto.

### E2 — ToolHive vMCP Tier 1 shadow, solo se operator lo chiede

**Setup:** loopback `127.0.0.1`, optimizer FTS5 Tier 1, niente TEI, 2–3 backend sintetici/PUBLIC, audit on, admin non esposta, segreti assenti o dummy, RAM reservation executor.  
**Misure:** PSS gateway+backend+runtime, schema effettivo, find/call turni, miss/task corretto, latenza p50/p95, crash/timeout, hot reload/attach senza restart client, denial audit.  
**Gate:** PSS totale residente ≤150 MB hard, schema meta ≤700 token, qualità non inferiore, miss/task corretto −20% o −1 turno, zero critici/egress non previsti.  
**Rollback:** stop vMCP/container, rimozione profilo, core-lite invariato, config/ledger shadow archiviati o cancellati solo con gate.

### E3 — Bake-off Mikko mcp-gateway isolato, solo licenza accettata

**Setup:** binario pinnato/hash, loopback/stdio, backend sintetici/PUBLIC, admin off o loopback, pinning attivo, niente credenziali reali.  
**Gate:** stessi di E2, più verifica PolyForm Noncommercial compatibile con uso personale e nessuna redistribuzione impropria.  
**Rollback:** rimozione binario/config shadow; Atlas resta canonico.

### E4 — Registry/bundle quarantine importer offline

**Setup:** fixture `server.json`/manifest bundle, nessun download/esecuzione.  
**Gate:** candidate card completa, licenza/provenance/digest/hash, scan poisoning, data-class prudente, nessun segreto, operator gate prima shadow.  
**Rollback:** candidate resta quarantena o viene scartata nel registro.

### E5 — A/B reale 9–12 task

**Varianti:** A core-lite originale, B Atlas CLI, C meta-router MCP, D eventuale gateway shadow sopravvissuto a E2/E3.  
**Task:** shadow list, blocked, Wolfram PUBLIC, SymPy INTERNAL, skill risk, arXiv PUBLIC, profilo restart, rug-pull, timeout outcome_unknown, secret canary refusal.  
**Gate promozione:** almeno 25 campioni reali/variante per promozione live, zero critici, qualità non inferiore, beneficio miss/task corretto ≥20% o −1 turno medio, RAM/schema dentro budget, gate operator.  
**Rollback:** profilo gateway rimosso; meta-router/Atlas restano.

---

## 7. Cosa non fare

- Non installare ContextForge/agentic-community residenti su `local-host`.
- Non dare all'LLM tool per aggiungere/installare/configurare server MCP.
- Non fare bulk import/install da registry, bundle, mcp-hub o mcpm.
- Non creare un secondo vault segreti o sync config con credenziali.
- Non esporre gateway/admin UI su LAN/Tailscale senza auth forte, gate operator e bisogno nominato.
- Non usare embedding TEI residente per cercare tool finché FTS5 max 3 non fallisce su outcome reali.
- Non promuovere `call_tool`/`gateway_execute` generico fuori admission tipizzata.
- Non confondere aggregazione con risparmio: più backend residenti possono aumentare RAM, schema, poisoning e turni.
- Non sostituire Atlas con registry esterno: Atlas contiene stato, limiti, gate, outcome e contesto personale che un registry pubblico non conosce.

---

## 8. Conclusione operativa

Il documento gateway è utile perché conferma direzione e fornisce controlli maturi: optimizer, virtual profile, container isolation, Cedar/audit, registry metadata, pinning anti-rug-pull. Ma FangBridge è già più vicino alla forma giusta per operator: **conoscenza indicizzata, superficie piccola, lazy governato, RAM manager, outcome e gate**.

Prossimo passo sensato, quando operator lo decide: implementare **P-G1 fingerprint/rug-pull + P-G2 profili dichiarativi + P-G4 registry quarantine** come pattern locali leggeri. Un gateway esterno shadow ha senso solo come esperimento E2/E3 con gate duri; oggi non è il collo di bottiglia.

**Stato epistemico:** licenze/funzioni principali verificate su fonti ufficiali/progetto; RAM ContextForge e Docker sono misure/claim terzi o default, non misure su `local-host`; conformità stateless completa non assunta per nessun gateway; benefici token vendor non trasferiti. Nessuna modifica eseguita.
