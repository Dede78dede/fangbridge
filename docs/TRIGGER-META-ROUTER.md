# Mappa trigger meta-router — Fase 22

`fang_propose(prompt)` restituisce profilo, categoria A-E, stato promoted/potential/fallback,
confidenza, sequenza server/tool read-only-first, alternative, approvazione e fallback.

## Regole
- Soglia anti-rumore 0.55: sotto soglia fallback diag+epistemic, nessuna attivazione specifica.
- A/B/C/E promossi: proposta automatica, agente principale decide, subagenti read-only salvo scrittura sandbox/full mode.
- Potenziali A/B/C: solo segnalati con status=potential, profilo sperimentale/memoria, test tool reale prima promozione.
- D privilegiato: sempre approval_required=true, sequenza read-only-first, gate L1 ask/deny, segreti nominati.
- F/G: mai proposti; restano in REGISTRO-SCARTI.md per revisione finale.
- Metriche: proposte in logs/proactive-proposals.jsonl; accettazione/esito da registrare in logs/proactive-outcomes.jsonl con ts/server/outcome/latency_ms.
- Fallback errori server: diag+epistemic, poi core MCP; nessun retry privilegiato automatico.

## Trigger principali
| Contesto/intento | Categoria | Profilo | Sequenza |
|---|---|---|---|
| diagnosi/errore/health | A | coding | diag → systemops → error-boundary |
| contratto/schema | A | coding | contract → audit |
| sicurezza/segreti/scan | A potential | coding | security-scan → audit |
| memoria/contesto | B | memoria | mem-context → memory → semantic-cache |
| wiki/embedding | B potential | memoria | wikillm/embed → semantic-cache |
| geocoding/mappa | C | web | geocoding |
| traduzione/dizionario | C | web | it-en-dict |
| roma/pianificazione | C potential | sperimentale | roma solo segnalato |
| ssh/apt/google/telegram/db/auth/sync | D | privilegiato | read-only-first con approvazione |
| contesto lungo/token/prompt | E | nicchia | offloader/tokenflux/pruner/prompt-opt/optimizer |
| costo zero/ollama locale | E | nicchia | zero-cost/evo/ollama-functions |
| governance/PII/stitch | E | nicchia | stitch_governance → stitch |
| genera MCP/YAGNI/skill | E | nicchia | mcp-generator/ponytail/skill-connector |
| lean4/prova formale/assiomi/sorryax | A potential | matematica | lean_status → lean_diagnostics → epistemic (Fase39, 0,80; backend assente) |
| rag/corpus/archivio kaprekar, kaprekar+teorema/definizione/fonte/citazione/stato epistemico | A | matematica | kaprekar_rag_search → epistemic (Fase45, 0,96; retrieval read-only citazioni/stato, distinto da calcolo orbita) |
| kaprekar/attrattore/6174 | A | matematica | kaprekar_orbit → kaprekar_classify → epistemic (Fase32, 0,90) |
| simbolico/identita/equazione/controesempio/z3 | A | matematica | sympy_verify → z3_counterexample → epistemic (Fase32, 0,85) |
| ottimizzazione discreta/knapsack/cp-sat/or-tools | A potential | matematica | ortools_status → discrete_optimize → epistemic (Fase42, 0,80; CP-SAT assente, B&B stdlib esatto con gap dichiarato) |

## Fase 44 — valutazione offline (2026-12-22)
Candidato NB rescue valutato offline (`scripts/fang-trigger-eval`,
dataset `evals/trigger_dataset.json`): holdout sintetico 0,8714 vs
regole 0,8571, 1 critico D residuo ("sincronizza" non matcha
`sync`). Gate zero-critici non passato: regole sopra restano
l'unica decisione live; gap pattern in docs/64, non applicati.

## Fase 45 — RAG Kaprekar (2026-12-22)
Trigger retrieval specifico (0,96) prima del generico calcolo
Kaprekar (0,90+hits): intento corpus/citazione/stato -> RAG;
orbita/attrattore -> SymPy; dimostra/teorema senza corpus -> prova.
Verificato su 4 prompt discriminanti (docs/65).

## Connessioni + Fase 48 metriche (2026-12-22)
- Trigger connessioni/tailscale/adb/shizuku/tethering/kde connect:
  categoria D privilegiato approval_required, sequenza read-only-first
  fangbridge-android, esecuzione fang-connessioni solo dopo conferma,
  gate L1 ask (status/dry-run allow).
- Metriche reali al 22 dicembre 2026: proposte 50 (47 con categoria:
  A23 B6 C8 D4 E6; promoted 33, fallback 11, potential 3), outcome
  registrati 0 (`proactive-outcomes.jsonl` mai creato dal chiamante):
  accettazione non misurabile. Da Fase 48 registrazione futura con
  `scripts/fang-proactive-outcome` (accepted/rejected/used/error,
  server, latency_ms, mai prompt); report con `fang-proactive-metrics`.
