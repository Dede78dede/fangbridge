# Fase157 — Task frontend reale Fase1 (2026-12-26)

Task session-pack `frontend-session-reale` [internal/pro], verifier operator,
gate operator presente/nessun cambio config. Evidenze tecniche raccolte
01:40-01:42 CET su porte isolate 17878-17887, senza usare porta7878 e senza
toccare la sessione CodeWhale TUI gia attiva. Nessun prompt modello e nessun
token/costo modello. Outcome registrato in Fase158 dopo qualita operator 1.

## Stato iniziale
- HEAD `edeedb9`, dirty solo `docs/deepseek-pinning-monitor.md` esclusa.
- Launcher `--status`: nessuna sessione 127.0.0.1:7878; dry-run controllato
  ask e osservazione plan corretti. Desktop/menu FangBridge eseguibili,
  azioni libero/osservazione/status/dry-run presenti.
- CodeWhale0.10.5; TUI preesistente RSS circa306MB poi285MB, rimasta attiva.
- RAM totale3420MB, MemAvailable1715MB, swap usato598MB, PSI memory0.
- Sabato off-peak DeepSeek; prossimo peak lunedi2026-12-28 02:00 CET secondo
  contract launcher. Nessuna chiamata modello comunque.

## Avvio, reconnect, chiusura
- Profilo osservazione porta17878: listener solo127.0.0.1, porta aperta entro
  circa1s; root200 7525 byte, prima risposta451ms, reconnect1,4ms.
- Profilo controllato ask porte17879-17887: root/health200; API workspace,
  providers, threads e stream-ticket senza auth401. Bootstrap monouso
  scambiato303 verso root con proof fragment e cookie
  `codewhale_web_session` HttpOnly SameSite=Strict; riuso bootstrap401.
- Con cookie+header proof: runtime/info, workspace/status, providers,
  threads200; stream-ticket POST200; reconnect autenticato dopo2s200.
  Latenze API circa3-62ms, providers345ms prima lettura.
- SIGINT processo launcher: wait_rc0, porta chiusa, nessun residuo frontend.
  Ripetuto su ogni porta isolata.

## RAM/CPU e attriti tecnici
- Processo web RSS osservato180-232MB nei primi secondi; CPU media vita
  processo32-78% durante startup, non misura steady-state. MemAvailable
  sceso a1529MB durante primo avvio e tornato1712MB dopo chiusura.
- `xdg-open` figlio defunct RSS0 durante test SSH: BROWSER=/bin/true non ha
  impedito tentativo apertura browser; nessuna GUI nuova osservata da SSH e
  TUI preesistente intatta. Da validare con operator se doppio clic apre una
  sola finestra e se chiusura browser lascia server attivo fino Ctrl-C.
- Log segnala `.env` workspace non caricato per secure-open symlink: stato
  noto architettura segreti, frontend/API partiti comunque.
- Approvazioni: permission-mode ask e tipi evento approval presenti nel
  client, ma nessun prompt/tool eseguito; flusso approvazione end-to-end e
  qualita percepita NON dimostrati in questa prova tecnica.

## Verdetto tecnico / giudizio operator
PASS tecnico avvio loopback, auth bootstrap monouso, reconnect autenticato,
stream-ticket, stop pulito, nessun residuo/secondo stato.

operator ha assegnato qualita **1** il 2026-12-26 01:47 CET, dopo la spiegazione
semplice del task. La sua risposta non dichiara una nuova prova GUI in quel
momento: va quindi letta come valutazione dell'esperienza frontend gia
confermata funzionante il 2026-12-25 ("Ottimo il frontend funziona"), integrata
dalle evidenze tecniche Fase157, non come prova fresca di doppio clic,
finestra unica o approvazione end-to-end. Critico: no. Outcome id14 registrato
in Fase158, route pro, internal, verifier operator, source operator-session.
