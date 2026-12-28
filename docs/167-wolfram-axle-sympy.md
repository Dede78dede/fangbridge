# 167 — Wolfram/AXLE/SymPy locale governati

Data: 26 dicembre 2026. Implementazione doc166, commit locale, nessun
push/promozione core-lite/registrazione.

## Implementato

- `src/fangbridge/math_formal.py` + `scripts/fang-math`
  `plan|wolfram|axle|sympy`, config `config/math-formal.toml`.
- Admission deterministica prima egress: Wolfram/AXLE solo PUBLIC,
  INTERNAL solo SymPy locale, SECRET negato ovunque, evaluator Wolfram
  solo `--operator-ok` (approvazione operator), tool/operazioni allowlist.
- **Wolfram opt-in L3 PUBLIC**: client MCP Streamable HTTP one-shot
  anonimo `agenttools.wolfram.com/mcp`, tool Alpha/Context automatici,
  evaluator gate operator, query ≤500 char, output ≤8000, timeout 30s,
  cache locale hash 700/600, quota dichiarata **UNKNOWN** (non
  pubblicata), nessun retry, nessun schema residente.
- **AXLE shadow PUBLIC**: wrapper HTTP subset
  `check/verify_proof/extract_decls/repair_proofs` su
  `axle.axiommath.ai/api/v1/<tool>`, Bearer `AXLE_API_KEY` solo da
  `secrets.env` 600 per nome (mai log/argv/report), environment
  `lean-4.28.0` da riverificare a registrazione, codice ≤20000 char,
  timeout 120s, `share_url` vietato in input e rimosso da output.
  Chiave assente verificata per nome: stato **blocked** dichiarato,
  registrazione/chiave gratuita operator (fase doc164 estesa).
- **SymPy locale shadow**: 8 operazioni allowlist
  simplify/factor/expand/solve/diff/integrate/series/limit, parser AST
  matematico proprio senza eval/import/attributi/subscript/lambda,
  limiti nodi/costanti/esponenti/factorial, subprocess bounded
  CPU 5s, RAM 512MB rlimit, timeout 10s, env figlio senza segreti,
  output ≤8000. INTERNAL ammesso locale.
- Catalogo 81→84 (live21/opt_in33/shadow15/blocked11/excluded4),
  componenti 64→65 (`math-formal` shadow), partizione
  A33/B15/C21/D15=84, owner lazy dichiarato, cohesion docs80–167,
  CI test167 in entrambi gli step.

## Esperimenti

- **Wolfram 10 query PUBLIC note**: 10/10 corrette a lettura umana
  (8/10 match substring automatico; solve `x=±2` e somma `π²/6`
  corrette in unicode), latenza 7,1–10,6s mediana ~9,0s, cache
  seconda chiamata istantanea. Quota consumata ignota: non batch,
  non dipendenza critica.
- **SymPy 7 operazioni comparabili**: 7/7 corrette, latenza
  subprocess 1,41–1,83s mediana ~1,43s, child RSS ~64MB. Locale più
  veloce e privato: canonico per simbolico ordinario; Wolfram
  cross-check/knowledgebase/somme/primes/Fibonacci.
- **AXLE**: mock transport verify_proof ok, share_url rimosso, chiave
  mai in output; live blocked senza chiave (exit4 dichiarato).
  Esperimento 3 prove (inclusa sorry/assioma invalida) dopo chiave
  operator.
- **Payload ostili SymPy**: 15/15 rifiutati parser (import/eval/os/
  attributi/subscript/lambda/factorial e potenze enormi/keyword).
- Outcome ledger id30 Wolfram free_public quality1, id31 SymPy
  deterministic quality1, id32 AXLE blocked_gate; verifier
  fase167-eval risposte note, non giudizio operator, nessuna promozione.

## Verifiche

Test Fase167 8 passed; subset pertinenti, cohesion findings[],
discover84 findings[], partition sum_ok, unmapped[], leak/diff
puliti (dettagli report chiusura fase). Mypy modulo mirato.

## Gate e rollback

Promozione shadow/opt-in→live solo outcome reali, zero critici,
beneficio misurato, gate operator; mai core-lite. AXLE sblocco:
registrazione operator, chiave in secrets.env 600, verifica
environment/quota/privacy, 3 prove PUBLIC. Rollback: rimozione
capability/catalogo/componente, revoca chiave AXLE operator, cache
locale cancellabile senza perdita stato.
