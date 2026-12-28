# Fase69 — Skill registry interno shadow

Stato: shadow, nessun registry remoto/auto-install/live default.
Modulo `src/fangbridge/skill_registry.py` stdlib: manifest SKILL.md
locali con hash SHA256, version, provenance, permessi inferiti
conservativi, classe dati, trusted solo locale senza risk flag.
Indice FTS5/BM25 in memoria, discovery progressiva max 3 summary,
`skill_get` excerpt limitato, `skill_audit` rischi. Schema 3 tool
circa 148 token approssimati.
Guard: pattern prompt-injection/secret exfiltration/curl-pipe-shell/
auto-install/bypass esclusi da search e marcati audit; skill terzi
non trusted finche revisione/hash pin operator.
Eval: recall/precision@3 FTS5 vs grep baseline su casi etichettati.
Rollback: rimuovere modulo/script/test/doc, nessun daemon/config live.
Gate live: eval skill reali, zero critici, schema netto approvato.

Verifica local-host 2026-12-24: scan 288 skill reali, trusted 188, risky 100
(soprattutto mentions-secrets conservativo), injection flag 1.
Eval etichettata 10 query: FTS5 pesato nome/descrizione/tags/body
recall@3 1.0 precision@3 0.3333; grep recall@3 0.9 precision@3 0.3.
Schema 3 tool circa 148 token. Test unittest 4 passed.
