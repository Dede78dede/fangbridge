# Doc177 — Pacing MCP meta-router A/B (P0 riprova)

Correzioni: skill precaricata template fang_use esatti, nomi reali
`mcp_fangbridge-metarouter_fang_*` via execute_tools batch (tool non
nel registry dichiarato), niente discovery, max-tool 16/turno,
broker SymPy operazione allowlist (factor x**2-1), plan-act
plan-validate JSON (ready_to_act), envelope MCP compatto semantico
+ exact handle cache 600, titoli arXiv estratti da output troncato.

A/B 9 task Flash/low off-peak cap25k full-access:
| variante | miss | hit | output | turni | tool | latenza s | RSS MB | costo USD | qualita |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| B Atlas CLI | 22130 | 39296 | 2413 | 3 | 4 | 32,1 | 243 | ~0,0049 | 9/9 |
| C MCP pacing C5 | 12651 | 40576 | 4931 | 3 | 2 | 34,7 | 242 | ~0,0050 | 8/9+arxiv BLOCKED onesto |
Iterazioni C: C1 nomi senza prefisso cap miss superato 30132;
C2 nomi prefissati miss12806 qualita parziale output troncati;
C3 estrattore modello miss11783; C4 auto-troncamento miss2884
qualita bassa; C5 output intero compatto miss12651 qualita 8-9/9.
Gate miss-20% PASS (-43% vs B), turni pari, zero critici.
Keep shadow: n=1, arxiv inner-call budget, promozione solo
outcome>=25/variante+beneficio+gate operator. CLI Atlas canonica.
