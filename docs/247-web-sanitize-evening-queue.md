# Fase247 — Sanitizzazione web + coda serale seriale (2026-12-28)

Pattern adottati, componenti esterni no (analisi doc246 workspace):
FireClaw-proxy -> sanitizzazione deterministica; Sleepytoken -> coda
serale approvata. FreeLLMAPI/FireClaw-MoJo/Firecrawl-self-host scartati,
DroidPod/Sleepytoken/FireClaw-proxy observe: vedi REGISTRO-SCARTI.

## web-sanitize (shadow)
- `src/fangbridge/web_sanitize.py` + `scripts/fang-web-sanitize`
  (stdin/file, `--audit-only`, `--operator-quarantine-view`).
- Strip script/style/iframe/form/svg/hidden/commenti, controlli
  invisibili/bidi, link javascript:/data:, scan injection EN/IT,
  delimitazione `UNTRUSTED_WEB_DATA` con SHA-256. Zero rete, zero token.
- Findings high = quarantena: agente riceve solo avviso hash/motivo;
  grezzo/sanitizzato vista operator fuori agente, nessun bypass.
- Integrato in Crawl4AI shadow: `markdown_head` grezzo sostituito da
  `agent_text` sanitizzato/delimitato + audit hash/codici (mai contenuto).
- SECRET mai; web/free solo PUBLIC pubblicabile.

## evening-queue (shadow)
- `src/fangbridge/evening_queue.py` + `scripts/fang-evening-queue
  add|list|claim|complete|report`. Stato fuori repo 700/600.
- Solo task `--operator-ok` (niente mining note/sessioni), SECRET rifiutato,
  cap token <=50k/tempo <=240min, claim seriale con lock (un running),
  branch separato proposto, report mattutino.
- Merge solo manuale operator/certifier; push/deploy/azioni esterne vietati
  in ogni task; nessun daemon/timer nuovo, esecuzione resta operatore/agente
  sotto budget wrapper esistente.

Rollback: rimuovere wrapper/moduli e ripristinare markdown_head in
external_tools_shadow; stato coda fuori repo cancellabile da operator.
Promozione: outcome reali + gate operator, mai live/default automatico.
