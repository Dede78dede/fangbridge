# 165 — Chiusura della fase di sviluppo FangBridge/CodeWhale

Data: 2026-12-26.

## Dichiarazione

La fase di sviluppo è chiusa sulle evidenze disponibili: il sistema
personale è integrato, verificato e pushato nel repository privato;
le parti shadow/opt-in restano dichiarate tali e non sono state promosse
senza outcome. La chiusura non significa che ogni idea futura sia stata
implementata, né che i residui sotto siano spariti.

## Evidenze di chiusura

- Core-lite CodeWhale 3 MCP, catalogo capability e componenti coerenti,
  discover/shortlist con classe dati esplicita, lazy executor/RAM shadow,
  budget wrapper, report skeleton e outcome ledger privacy-safe.
- Fasi 91-96, vNext R0-R8, integrazione lazy/RAM/executor, P2 ridotto,
  hermetic CI/coverage, DSH shadow, ACI/Plan/Git e session-pack uso reale
  completati e documentati doc129-162.
- Doc163: mypy skill_registry fuori ratchet, memory merge reale additive
  con backup600/integrity/rollback, freelm A/B PUBLIC 3/3 contro
  free-pool 3/3 senza vantaggio sufficiente, maintenance daily free-only
  verificata, cloud non necessario senza bisogno nominato, DSH fermo.
- Doc164: fase dedicata registrazione operator per Inferway, Malibu, AI21
  e Baseten, con stop no-card/EU/privacy e chiavi solo in secrets.env 600.
- Verifiche finali locali e CI remota riportate nel recap di consegna:
  cohesion, discover, E2E, mypy, leak scan, diff-check, test pertinenti,
  commit e push privato con pinning esclusa.

## Residui espliciti, non chiusi artificialmente

1. **Registrazione operator**: Inferway, Malibu, AI21 e Baseten non sono
   registrati da Muse. Servono account/chiavi di operator secondo doc164,
   poi eval PUBLIC uno alla volta.
2. **Promozione outcome**: executor, meta-router/cascade e DSH non sono
   promossi live. Servono 25 campioni validi per variante, qualità
   etichettata, zero critici, beneficio misurato e gate operator.
3. **Maintenance temporale**: timer daily free-only attivo e ultima run
   success; gate T0+3/T0+7/T0+14 da osservare nel tempo, senza forzare
   run aggiuntive o fallback a pagamento.
4. **Metriche 4 gennaio 2027**: controllo gateway/router/meta-router,
   registro scarti, uso reale profili e bisogno WebUI/OpenFang resta
   appuntamento di revisione, non sviluppo aperto.
5. **DSH**: fermo shadow/opt-in; usage/costo UNKNOWN e ACP bloccato da
   credenziale fuori gate. Nessun external-consent o bridge community.
6. **Cloud**: Neon/Workers/B2/Render non integrati perché nessun bisogno
   nominato dimostrato; riaprire solo per caso d'uso concreto PUBLIC o
   backup cifrato approvato.
7. **Blocked motivati**: Kokoro, DiffCI promozione, Serena RAM, attach
   MCP mid-session e purge/vector restano fuori finché evidenza o bisogno
   non cambiano.

## Modalità dopo la chiusura

Uso reale operator con outcome, manutenzione giornaliera free-only,
registrazioni doc164 quando operator le fa, revisione metriche
4 gennaio 2027. Nuovo sviluppo solo per bisogno nominato, bug dimostrato
o outcome che giustifica una promozione; niente loop sintetici, niente
secondo stato agente, niente shadow promosso per entusiasmo.
