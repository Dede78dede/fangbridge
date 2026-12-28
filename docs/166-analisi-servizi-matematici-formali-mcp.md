# 166 — Servizi matematici/formali MCP: integrazione effettiva e pragmatica

Data: 26 dicembre 2026. Solo analisi online: nessuna registrazione, configurazione o installazione.

## Verdetto

Integrare **due confini esterni governati** e **una capability locale**:

1. **Wolfram Cloud MCP — SÌ opt-in L3 PUBLIC** per calcolo simbolico/knowledgebase e cross-check.
2. **AXLE Lean — SÌ opt-in/shadow PUBLIC** per verifica/repair Lean senza installare Mathlib su `local-host`; registrazione/chiave operator.
3. **SymPy locale FangBridge — SÌ shadow** come CLI lazy one-shot sicura, non MCP residente di terzi.

Non integrare come dipendenze: icme-preflight come guardrail, SageMath MCP residente, SymPy MCP upstream/fork così com'è, MCP-RoCQ, CoCalc come API agente. Cloud generale resta decisione doc154: Workers webhook PUBLIC, Neon DB test sintetico, B2 backup cifrato shadow, Render preview; nessun secondo FangBridge cloud.

Regole comuni: mai core-lite/default; discover/shortlist max3; classe dati prima dell'egress; PUBLIC remoto, INTERNAL solo locale o gate operator esplicito, SECRET mai; output troncato; timeout/RAM reservation/outcome; rollback rimozione capability/token.

## Tabella sì/no

| Servizio | Sì/No | Classe | Uso pragmatico | Motivo decisivo |
|---|---|---|---|---|
| Wolfram MCP | **SÌ** | opt-in L3 PUBLIC | WolframAlpha/Context, evaluator con approvazione | ufficiale, remoto anonimo, 3 tool, zero RAM locale |
| AXLE Lean | **SÌ** | opt-in/shadow PUBLIC | `verify_proof/check/extract_decls/repair_proofs` via HTTP/CLI subset | Lean/Mathlib cloud, strict verify, evita RAM/disco locale; chiave operator |
| Z3 icme-preflight | **NO guardrail / osservare** | shadow PUBLIC eventuale | solo `check_logic` sintetico comparativo | 14 tool inclusi account/top-up, estrazione black-box, repo non disponibile, privacy reasoning |
| SageMath MCP | **NO residente / osservare** | heavy opt-in futuro | solo bisogno nominato oltre SymPy, container one-shot | 40 tool/schema, runtime ~1 GB, esempio container memory 4g su local-host 3,3 GB |
| SymPy MCP terzi | **NO** | scartare upstream/fork | sostituire con CLI locale FangBridge | upstream non mantenuto, `parse_expr/eval` arbitrario, 32 tool, timeout assenti |
| MCP-RoCQ | **NO** | scartare | eventuale `coqc` locale bounded se serve Rocq | sperimentale, sintassi rotta dichiarata, Coq 8.19 vecchio, installazione locale |
| CoCalc | **NO agente / osservare manuale** | workspace umano PUBLIC | notebook Sage manuale occasionale | free 2 GB/no internet, account/upload, duplica Wolfram/AXLE/Sage; API esiste ma non conviene |

## 1. Wolfram MCP — SÌ opt-in

Fonti ufficiali: [Wolfram MCP](https://www.wolfram.com/ai/mcp/), [supporto connessione](https://support.wolfram.com/75237), [docs cloud](https://www.wolfram.com/ai/mcp/cloud/wolfram-mcp-cloud/).

Verificato: endpoint Streamable HTTP `https://agenttools.wolfram.com/mcp`, free small-scale/casual, nessuna autenticazione per endpoint standard, nessuna sessione/file upload-download, solo query tool inviate a Wolfram. Tool noti: `WolframAlpha`, `WolframContext`, `WolframLanguageEvaluator`; Wolfram raccomanda approvazione per evaluator.

Pro:
- calcolo simbolico/numerico e Knowledgebase curata, utile Kaprekar, serie, integrali, teoria numeri, unità/dati;
- 3 tool: schema molto più leggero di Sage/SymPy MCP;
- zero installazione/RAM locale, nessun segreto da gestire;
- input Wolfram Language leggibile e verificabile, buon secondo oracolo contro SymPy.

Contro/criticità:
- quota numerica non pubblicata: non dipendenza critica né batch;
- query esce verso Wolfram: PUBLIC only, niente documenti/ricerca privata non pubblicata senza gate operator;
- evaluator esegue codice Wolfram remoto: approvazione, timeout/output cap lato FangBridge, niente segreti nelle query;
- stateless: ogni call deve contenere contesto, può aumentare token se usato male;
- risultato autorevole non è prova formale: per teoremi serve Lean/AXLE o derivazione locale.

Soluzione applicabile: capability lazy `wolfram-public` profilo MCP opt-in restart oppure client HTTP MCP one-shot wrapper FangBridge. Shortlist solo intent matematica/knowledge; allowlist Alpha/Context automatici PUBLIC, evaluator ask operator. Cache locale hash query/risposta per evitare repeat. Esperimento: 10 query PUBLIC note contro SymPy locale, misura accuratezza/latenza/token/schema; promozione solo outcome reali.

## 2. AXLE Lean 4 — SÌ opt-in/shadow

Fonti ufficiali: [AXLE](https://axle.axiommath.ai/), [MCP server MIT](https://github.com/AxiomMath/axle-mcp-server), [verify_proof docs](https://axle.axiommath.ai/v1/docs/tools/verify_proof/), [troubleshooting limiti](https://axle.axiommath.ai/v1/docs/setup/troubleshooting/).

Verificato: servizio free pubblico, 14 tool Lean, MCP remoto `https://mcp.axiommath.ai/mcp` e locale `axiom-axle-mcp`, chiave gratuita da console operator; limiti concorrenza 20 richieste attive con chiave, 10 anonime HTTP, timeout default 120s/max 900s, worker cap memoria 16 GB remoto. Client/MCP MIT; servizio hosted separato, pricing/quota mensile non pubblicati oltre free/concorrenza.

Pro:
- valore alto per operator: Lean/Mathlib senza toolchain/cache pesante su local-host;
- `verify_proof` strict contro sorry/assiomi non whitelist/signature mismatch, più forte del solo compile;
- extract decls/proof states, repair/simplify/disprove utili loop agente;
- versioni Lean/Mathlib multiple e ambienti specialistici;
- HTTP API/CLI permette subset lazy invece di esporre 18 tool MCP nel contesto.

Contro/criticità:
- codice/prova inviati ad Axiom: PUBLIC o ricerca che operator accetta di esporre; INTERNAL gate esplicito, SECRET mai;
- `share_url` crea URL permanente inputs/result: vietare default;
- chiave/account operator, privacy/retention/training non dimostrati dalle pagine lette;
- schema MCP completo probabilmente pesante e tool repair possono indurre loop token;
- free senza SLA/quota durevole: fallback locale Lean o stop dichiarato;
- repair deterministico non sostituisce comprensione: ogni patch riverificata e diff review operator/Muse.

Soluzione applicabile: wrapper lazy `fang-axle` HTTP subset `check`, `verify_proof`, `extract_decls`, `repair_proofs`; chiave solo secrets.env 600 loader per nome; timeout FangBridge 120s default, una richiesta alla volta, output errori troncato strutturato, niente share_url. MCP completo solo profilo opt-in separato se A/B dimostra vantaggio schema. Esperimento: 3 prove PUBLIC note, una con sorry/assioma nascosto deve fallire, misura latenza/token; rollback revoca chiave/rimozione capability.

## 3. Z3 icme-preflight — NO come guardrail

Fonti: [prodotto ICME](https://www.icme.io/product), [blog formalizzazione](https://blog.icme.io/neurosymbolic-approaches-to-natural-language-formalization-what-is-state-of-the-art/). Endpoint dichiarato `https://api.icme.io/mcp`, 14 tool, `check_logic` free no account secondo listing; prodotto completo orientato policy agent, account/API key e check a pagamento circa centesimo secondo blog.

Pro:
- idea corretta: solver deterministico meglio di LLM judge per vincoli formalizzati;
- remoto zero RAM, check_logic può trovare contraddizioni quantitative semplici;
- receipt ZK interessante per audit terzi, non bisogno personale dimostrato.

Contro/criticità decisive:
- formalizzazione linguaggio naturale→SMT resta probabilistica/black-box: Z3 prova formula estratta, non intento originale;
- 14 tool includono account/top-up/card: superficie schema/privilegi inutile e pericolosa in core;
- reasoning/policy inviati a terzi, privacy/SOC2 hosted non dimostrati per uso personale;
- repository collegato non disponibile nei listing, maturità/licenza/audit non verificabili;
- claim “jailbreak-proof” eccessivo: agente può saltare MCP, mentire sui fatti o formalizzazione può omettere vincoli;
- duplica PolicyEngine/admission FangBridge già deterministici e locali.

Soluzione applicabile: **Z3 locale**, non icme. Capability lazy one-shot Python `z3-solver` o SMT-LIB subprocess bounded, input strutturato generato da policy FangBridge, output SAT/UNSAT/model/unsat-core. INTERNAL resta locale. icme solo esperimento shadow PUBLIC 5 contraddizioni sintetiche contro Z3 locale; scartare se non batte accuratezza/latenza/schema.

## 4. SageMath MCP — NO residente, osservare heavy

Fonte progetto: [XBP-Europe/sagemath-mcp](https://github.com/XBP-Europe/sagemath-mcp). Verificato dai risultati: 40 tool, sessione Sage persistente per client, AST deny-by-default, container hardened come boundary reale, MIT wrapper e Sage GPL-2.0-or-later runtime separato, immagini firmate/SBOM. Runtime passagemath circa 1 GB al primo download; esempio container `--memory 4g`.

Pro:
- ampiezza matematica superiore SymPy: algebra, teoria numeri, gruppi, grafi, curve ellittiche, combinatoria;
- sicurezza progettata meglio di molti MCP: AST policy, container, provenance;
- locale: dati non escono, sessione persistente utile esplorazione.

Contro/criticità decisive su local-host:
- 40 tool/schema e sessione worker residente contro core-lite/token/RAM;
- download/runtime e container memory 4g incompatibili come default su 3,3 GB totali;
- AST non è boundary sufficiente senza container; container aggiunge manutenzione/immagine pesante;
- duplica SymPy/Wolfram per gran parte uso operator;
- maturità giovane, versioni rapide: pin/hash e test obbligatori.

Soluzione applicabile: nessuna installazione ora. Se emerge problema Sage-specifico nominato, esperimento heavy one-shot container con RAM manager, un solo heavy, timeout, niente sessione persistente, misura PSS/schema/accuratezza contro Wolfram+SymPy. Promozione solo beneficio dimostrato e gate operator.

## 5. SymPy MCP — NO terzi, SÌ capability locale propria

Fonti: [audit/fork](https://glama.ai/mcp/servers/laguchoritarik/lag-sympy-mcp), [autore upstream](http://www.stephendiehl.com/posts/computer_algebra_mcp/). Upstream `sdiehl/sympy-mcp` Apache-2.0 ma non più mantenuto; circa 32 tool; `parse_expr` usa eval e consente codice arbitrario. Fork mantenuto aggiunge parser sicuro per nuovi tool, ma restano percorsi legacy eval, resource exhaustion senza timeout e HTTP bind rischioso secondo README/audit.

Pro:
- SymPy già nello stack operator, locale/privacy, ottimo calcolo simbolico riproducibile;
- tool strutturati riducono errori aritmetici LLM;
- RAM one-shot contenuta rispetto Sage.

Contro:
- MCP terzi schema grande, stato sessione e superficie eval sproporzionati;
- HTTP senza auth o bind ampio sarebbe inaccettabile;
- fork giovane/non ufficiale, sicurezza incompleta.

Soluzione applicabile migliore: `fang-sympy` CLI lazy locale, 5 operazioni allowlist `simplify/factor/solve/diff/integrate` più `series/limit` se serve, parser AST matematico proprio senza eval/import/attributi, limiti dimensione/esponenti, subprocess systemd scope MemoryMax/timeout/output cap, JSON strutturato. INTERNAL ammesso locale. Esperimento 20 espressioni note + payload ostili, confronto token/latenza con Wolfram.

## 6. MCP-RoCQ — NO

Listing progetto: [MCP-RoCQ](https://mcp.so/servers/mcp-rocq). Tre tool `type_check/define_inductive/prove_property`, MIT, ma richiede Coq Platform 8.19 locale e README dichiara client non usa correttamente tool per sintassi invalida/sperimentale.

Pro: Rocq/Coq locale privacy, schema piccolo, dependent types.
Contro: maturità insufficiente, toolchain vecchia/pesante, stato coqtop e codice arbitrario locale, operator orientato Lean 4 più che Rocq, duplica AXLE per formalizzazione.
Soluzione: scartare. Se serve Rocq nominato, wrapper diretto `coqc` file temporaneo bounded/RAM manager e test, senza MCP sperimentale.

## 7. CoCalc — NO integrazione agente

Fonti ufficiali: [pricing](https://cocalc.ai/pricing/onprem), [HTTP API](https://cocalc.ai/docs/api/http-api), [CLI/API](https://cocalc.ai/features/api). Free hosted 2 GB RAM/4 GB disco progetto, network access solo piani pagati secondo pricing; CLI/HTTP API esistono con chiavi scoped per capability/progetto, contrariamente alla sintesi “non adatto API” in senso assoluto.

Pro:
- workspace Sage/Jupyter/LaTeX collaborativo maturo;
- API/CLI scoped migliori di una chiave ambient;
- utile manualmente per notebook pubblico o collaborazione.

Contro:
- account/upload/privacy, free no internet, secondo stato progetto;
- automazione agente duplica CodeWhale+FangBridge e Sage/Wolfram/AXLE;
- chiave `project:exec` è privilegio alto, lock-in file/notebook;
- RAM free 2 GB non risolve calcoli pesanti e latenza/rete aggiunte.

Soluzione: osservare manuale PUBLIC. Nessuna API key/MCP finché collaborazione o notebook condiviso non è bisogno nominato operator.

## Cloud doc154: aggiornamento

Nessuna modifica sostanziale: Render/Zeabur/Deno/Supabase/Neon/Mongo/Turso/R2/B2/Workers/Oracle/AWS restano classificati in doc154. I servizi matematici remoti Wolfram/AXLE sono più pragmatici del cloud generico perché danno capacità specialistica senza secondo runtime/stato. MCP custom cloud-admin/SQL/deploy resta vietato; wrapper lazy scoped è la forma corretta.

## Esperimenti minimi e gate

1. **E1 Wolfram PUBLIC**: profilo opt-in o client one-shot, 10 query note, evaluator ask, misura schema/token/latenza/accuratezza vs SymPy locale. Rollback rimozione profilo.
2. **E2 AXLE PUBLIC**: registrazione/chiave operator, wrapper subset, 3 prove inclusa una invalida sorry/assioma, niente share_url. Rollback revoca chiave.
3. **E3 SymPy locale**: CLI sicura 5-7 operazioni, payload ostili/resource exhaustion, RAM/timeout. Rollback rimozione capability.
4. **E4 Z3 locale vs icme**: 5 casi sintetici PUBLIC, Z3 locale canonico; icme solo confronto shadow.
5. **E5 Sage heavy**: solo problema nominato oltre SymPy/Wolfram, container one-shot RAM manager.

Promozione shadow→opt-in/live solo outcome reali, zero critici, beneficio token/qualità misurato, privacy classe rispettata e gate operator. Nessun servizio entra core-lite.
