# Doc173 — Meta-router: analisi opzioni entrypoint (Fase175)

Stato epistemico: sintesi importata/ricostruita in Fase175. Verificato
2026-12-26: nessun doc173/174 in `docs/` ne in `~/Downloads` (ricerca
per nome/contenuto); il contenuto seguente registra l'analisi e la
raccomandazione trasmesse ad operator, non un originale ritrovato.

## Problema
Capability Atlas (doc168-172) rende conoscibili 85 capability, 66
componenti, 120 server MCP, 288 skill senza schema residente totale,
ma l'entrypoint e solo CLI (`scripts/fang-capability`): CodeWhale deve
ricordare comandi e gate da instructions/hook. Serve scoperta/uso
guidato entro RAM local-host 3,3GiB, schema/token budget e gate esistenti,
senza promuovere shadow/opt-in a default.

## Opzioni
| Opzione | Schema residente | RAM | Gate/admission | Limite |
|---|---|---|---|---|
| Solo CLI Atlas | 0 | one-shot | Atlas | scoperta affidata a memoria/hook |
| Solo skill light | body on-demand | 0 | testuale, non eseguibile | nessun dispatch tipizzato |
| MCP con molti tool | alto, cresce con capability | residente | tipizzato | viola budget schema/RAM |
| Ibrido skill light + MCP 3-5 tool shadow | <700 token stimati | PSS <80MB da misurare | adapter Atlas allowlist | richiede profilo/restart esplicito |

## Criteri
Originale vince sui task semplici/core-lite; max3 card; shadow/opt-in
solo richiesta operator scope task; SECRET mai web/free/skill; blocked
spiega gate/fallback; CLI fallback canonico; rollback rimozione entry
profilo; nessuna promozione senza outcome reali + gate operator.
