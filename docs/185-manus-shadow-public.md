# Fase185 — Manus task shadow PUBLIC a costo zero controllato

Data: 2026-12-27. operator ha gia' un account Manus. Stato verificato:
`MANUS_API_KEY` **assente** da `~/.config/fangbridge/secrets.env`
(controllo per nome/valore non vuoto, valore mai letto). Integrazione
pronta in shadow, live bloccata finche' operator non crea/salva la chiave.

## Cosa serve da operator (unico passo)

1. Manus web app: **Settings -> Integrations/API (Developers)**.
2. **Create API Key**, nome `fangbridge-shadow`. La chiave e' mostrata
   una sola volta e ha **full access account**: trattarla come segreto
   primario, revocarla subito se esposta.
3. Su `local-host`, nel terminale utente:

   ```bash
   cd /path/to/fangbridge
   scripts/fang-manus install-key
   ```

   Il prompt e' nascosto (`getpass`): incolla la chiave, Invio. Viene
   scritta/sostituita solo in `~/.config/fangbridge/secrets.env`
   permessi 600, mai stampata. **Mai chiave in chat, git, argv o URL.**
4. Dimmi solo: "chiave Manus salvata". Verifico per nome e faccio una
   prima prova PUBLIC minima con cap crediti dichiarato.

Stop prima di salvare se: viene chiesta carta/top-up/auto-billing,
il piano non e' free, i crediti free non risultano disponibili, o i
termini/privacy non sono accettabili. Nessuna registrazione/spesa da
parte di Muse.

## Perche' task API, non provider chat

Manus API v2 (`https://api.manus.ai`) crea task agente asincroni:
`POST /v2/task.create`, `GET /v2/task.detail`,
`GET /v2/task.listMessages`, `POST /v2/task.stop`, header
`x-manus-api-key`. Non e' un endpoint chat OpenAI-compatible da mettere
nel free-pool: consuma crediti account in modo variabile per task.

Fonti ufficiali: https://open.manus.ai/docs/v2/authentication ,
https://open.manus.ai/docs/v2/task.create ,
https://open.manus.ai/docs/v2/task.detail .

## Adapter implementato

- `src/fangbridge/manus_shadow.py`: status per nome, install-key 600,
  validazione gate, body task, ledger crediti, run/poll/stop, transport
  live iniettabile, mock-eval deterministica senza rete/crediti.
- `scripts/fang-manus status|install-key|mock-eval|run`.
- `config/manus-shadow.toml`: policy dichiarativa, nessun segreto.
- Catalogo `manus-task-shadow` shadow PUBLIC; componente omonimo.

Body task sempre: `agent_profile=lite`, `share_visibility=private`,
`clear_connectors=true`, `interactive_mode=false`, locale it. Mai
connettori, skill, device/desktop, file, project, website o share
pubblico da questo adapter.

## Cap crediti: limite onesto

L'API riporta `credit_usage` nel detail, ma non offre in questa
integrazione un hard-cap preventivo garantito sul costo del task.
Quindi "costo zero" e' governato localmente, non promesso dal provider:

- ogni run live richiede `--operator-ok` e
  `--free-balance-confirmed` (operator conferma crediti free sufficienti);
- cap default 100 crediti/task, massimo locale 300/giorno e
  1500/mese, allineati al free daily/monthly noto;
- ledger fuori repo `~/.local/state/fangbridge/manus-shadow/`
  directory 700/file 600, riserva pessimistica del cap prima del
  create, solo hash prompt/metadati, mai prompt/chiave;
- polling detail: se `credit_usage > cap`, stop task immediato e
  stato `cap_exceeded` (crediti gia' consumati non sono rimborsati
  dall'adapter);
- timeout/errore ambiguo in create: `outcome_unknown`, mai retry
  cieco, riserva mantenuta nel ledger;
- deadline polling 900s, poi stato `deadline` senza nuovo task.

Prima prova consigliata dopo chiave: prompt PUBLIC brevissimo,
`--credit-cap 30`, verifica `credit_usage` reale e qualita' output.
Se il consumo minimo reale supera il cap utile, Manus resta shadow
manuale e non entra in rotazioni automatiche.

## Dati e output

Solo PUBLIC: ricerca/report/prototipi su materiale pubblico. Mai
INTERNAL, SECRET, PII, repo privato, segreti, connettori account.
Output Manus sempre `output_untrusted=true`: fonti, codice, link e
allegati vanno verificati da FangBridge/operator; nessuna esecuzione
automatica di istruzioni restituite.

## Verifica

Mock-eval e test Fase185 coprono: chiave assente/setup, install-key
600 senza echo, gate PUBLIC/operator/saldo/cap, body lite/private/no
connettori, cap-exceeded con stop, outcome_unknown senza retry,
ledger giornaliero pessimistico, output cappato, catalogo/componente.
Nessuna chiamata live, nessun credito consumato, nessuna promozione
live/default. Promozione solo outcome reali, beneficio misurato,
zero critici e gate operator.
