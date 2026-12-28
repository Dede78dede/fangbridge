# Doc174 — Raccomandazione meta-router ibrido P0 (Fase175)

Stato epistemico: sintesi importata/ricostruita in Fase175 (vedi
doc173: originale non presente in repo/Downloads alla verifica
2026-12-26). Raccomandazione trasmessa: implementare l'ibrido doc173.

## Raccomandazione
- Skill light `fangbridge-metarouter`: trigger, workflow
  search->show->plan->use, quando NON usarlo, full-access, blocked,
  fallback CLI. Corta, body on-demand.
- MCP entrypoint shadow 3-5 tool (scelti 5: `fang_search`,
  `fang_show`, `fang_plan`, `fang_use`, `fang_status`), schema
  compatto <700 token stimati (chars/4), PSS <80MB misurata.
- Adapter tipizzato su `capability_atlas` (build/search/show/plan/
  use/status): `fang_use` solo allowlist Atlas, `id`+`data_class`
  obbligatori, scope task default, `operator_ok` per shadow/opt-in,
  args cappati, timeout cappato, output cappato con flag, niente
  shell, niente segreti in args/log, SECRET negato web/free/skill.
- Profilo shadow dedicato per abilitare l'MCP; core-lite invariato;
  rollback = rimuovi entry dal profilo + restart.
- CLI `scripts/fang-capability` resta fallback canonico e superficie
  completa (list/activate/deactivate/full-access restano CLI).
- Catalogo/componente/cohesion/README/COESIONE/CI aggiornati, conteggi
  coerenti, test dedicati schema/gate/secret/use/PSS.

Implementazione ed evidenze: doc175.
