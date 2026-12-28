# 138 — Analisi critica report autoanalisi profonda CodeWhale

Report analizzato: `AUTOANALISI-PROFONDA-CODEWHALE-REPORT.md`, 155 linee,
16184 byte, SHA256 `ccdd4d38...192d6f`, HEAD dichiarato `8676960`.
Verifica read-only su local-host come utente `utente`, 2026-12-25 ~17:51 CET.

## Verdetto

Report buono e onesto su identità operativa, core-lite, catalogo 76,
livelli L0-L4, modello/provider UNKNOWN, shadow/blocked e limiti.
Non è però prova completa di autonomia lazy: tabella estensioni parziale,
categorie A/B/C/D non partizione esatta, formalizzazione con errori,
precedenza contraddittoria, metriche/token UNKNOWN e due gap reali non
diagnosticati correttamente: executor ledger in sandbox e shortlist
arXiv con `admitted:[]`.

## Correzioni dimostrate

1. **Executor ledger non è rotto.** Fuori sandbox,
   `scripts/fang-lazy-executor status` exit 0, ledger
   `~/.local/state/fangbridge/lazy-executor.sqlite3`, mode 600,
   outcomes 12 (ok7, denied2, denied_reservation1, exit_nonzero1,
   timeout_outcome_unknown1). In sessione CodeWhale sandbox
   workspace-write il path state fuori workspace non è apribile.
   Gap integrazione: profilo controllato deve concedere state dir
   dedicata, oppure executor deve avere status read-only/degradato e
   percorso state approvato; non riparare path/permessi a caso.
2. **Report duplicato nel repo.** Oltre a Downloads esiste copia
   identica untracked `AUTOANALISI-PROFONDA-CODEWHALE-REPORT.md` in
   `/path/to/fangbridge`, timestamp precedente. Dirty reale finale:
   pinning modificata + report untracked. Affermazione "nessun file
   modificato salvo report" e dirty finale solo pinning sono incomplete.
3. **Shortlist arXiv fallisce lo scopo.** Discover route ammette
   `arxiv-subset`; executor shortlist classifica profile-web,
   codewhale-web, transcript-recall e `admitted:[]`. Ranking/admission
   hook da correggere: candidati ammessi prima, o shortlist separata
   admitted/denied con arxiv incluso.
4. **Precedenza contraddittoria.** Report scrive operator > sicurezza,
   poi cita file sicurezza > operator come coerente. Ordine corretto da
   istruzioni core: sicurezza/sistema > operator > file > progetto >
   memoria > tool/web/skill.
5. **Limiti prompt superati/ignoti.** Report dichiara ~9 turni/~13
   tool contro max 8/12; token/costo UNKNOWN. Onesto, ma non PASS
   budget. Budget phase totals 0 perché TUI interattiva non alimenta
   ledger wrapper.
6. **Outcome non zero.** Executor outcomes 12 e outcome/A-B storico
   11 run esistono; mancano campioni/variante sufficienti e qualità,
   non "tutti" i campioni in senso assoluto.
7. **Invarianti parzialmente imposte da codice.** Selector/executor
   negano blocked/excluded, shadow non-infra, MCP/profili, fuori
   allowlist, INTERNAL/SECRET free, RAM/schema/concorrenza. Report le
   marca troppo spesso solo dichiarate/UNKNOWN. Resta buco formale:
   SECRET verso web pay con classe secret potrebbe passare selector;
   executor allowlist locale e env scrub mitigano, ma invariante
   `SECRET => ¬web` non è predicato esplicito completo.
8. **Admission non è boundary contro agente con write access.**
   Controesempio allowlist editabile è reale in workspace-write/full:
   determinismo impedisce auto-promozione accidentale, non modifica
   deliberata codice/config. Serve separazione permessi/profilo o
   approvazione diff per allowlist/policy.
9. **Categorie A/B/C/D non esatte.** Tabella solo 8 righe, conteggi
   approssimati/sovrapposti. Skill-registry è shadow (B), non A live;
   safedep-vet opt-in ma fuori executor allowlist; Serena blocked D,
   non scenario ammissibile uno alla volta; profile/codewhale-web C/D
   sovrapposti. Manca partizione 76 con conteggi A+B+C+D=76.
10. **Formalizzazione migliorabile.** `classe_dati ⊆ classe_ctx` è
    direzione sbagliata: serve `classe_ctx ∈ data_classes(c)` più
    vincoli free/web. Trust/privilegi/ram_p95/ultimo_test assenti o
    stimati. `O(log|C|)` selezione non dimostrato. RAM aritmetica
    1532-615=917 corretta; Playwright 419 ammissibile solo public/
    heavy uno alla volta, Serena 278 storica ma blocked/ram catalogo
    40, quindi deny per stato prima che RAM.
11. **Catalogo/componenti non riconciliati.** Catalogo 76
    live21/opt29/shadow11/blocked11/excluded4; componenti 62
    live18/opt16/blocked12/shadow11/excluded5. Report usa solo
    catalogo e non spiega mapping.
12. **Engram evidenza mista.** Search callable via CLI fallback
    `codewhale mcp call`, risposta []; MCP esposti dichiarati da
    snapshot. Distinguere tool diretto in sessione, CLI MCP e health.

## PASS / FAIL / BLOCKED / UNKNOWN corretti

- PASS: HEAD, core-lite, self-model/catalogo 76, L0-L4 conteggi,
  discover audit/route negazione, RAM snapshot/PSI, off-peak,
  modello/provider UNKNOWN onesto, shadow/blocked distinti.
- FAIL: executor status dentro sandbox; shortlist arXiv admitted vuota;
  report duplicato repo; limiti turni/tool; precedenza; tabella A-D.
- BLOCKED: attach MCP mid-session, profili restart, provider senza
  chiave, DiffCI/Serena/Kokoro, promozione shadow senza outcome/A-B
  sufficienti e gate operator.
- UNKNOWN: token/costo/latenza reali sessione, modello/provider,
  quota provider, CI remota, calibrazione confidence.

## Azioni prioritarie

1. Executor state dir approvata in profilo controllato o status
   degradato read-only; test in sandbox CodeWhale, non solo utente.
2. Shortlist ranking: admitted first, arxiv per query paper public;
   test regressione discover vs executor.
3. Report path unico Downloads, rimozione copia repo solo con operator;
   dirty check finale obbligatorio nel prompt.
4. Tabella A/B/C/D generata da catalogo+allowlist, conteggi somma 76,
   comando/classe/RAM/schema/gate per riga o file allegato.
5. Invariante SECRET ¬web esplicita in selector/executor + test;
   allowlist/policy diff gate in profili write.
6. Metriche TUI: usage visibile o wrapper; altrimenti costo resta
   UNKNOWN dichiarato, non stimato.
7. Capability card: trust, privilegi, ram_p95 misurato, ultimo_test,
   mapping catalogo-componenti.

Nessuna modifica su local-host durante analisi; nessuna lettura segreti;
nessun push/CodeWhale eseguito da Muse.
