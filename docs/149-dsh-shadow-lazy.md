# 149 — DSH shadow lazy/opt-in L3: governance ed esperimenti E1/E2

Data: 2026-12-26 (sabato, off-peak). Base: analisi doc147 workspace,
HEAD `bd4a9cc` CI verde, pinning dirty esclusa. operator: "Prosegui DSH
shadow". Nessun push, nessuna promozione live/default/residente.

## Implementato

- `config/dsh-shadow.toml`: stato shadow, livello L3, solo PUBLIC,
  modello `deepseek-v4-flash`, profilo headless, timeout 180s,
  reservation RAM 350MB, cap costo stimato 0,02 USD, output max 8000
  caratteri, segreti nominati solo `DEEPSEEK_API_KEY`, vietati
  external-consent/install-bundle/plugin-import/bridge-community/
  serve-acp/full-access/dati internal-secret.
- `src/fangbridge/dsh_shadow.py`: admission deterministica (data-class,
  azione vietata, cap costo, RAM via `ram_manager.admit_ram` one-shot
  heavy uno alla volta), `run_headless` bounded con timeout/reap,
  output troncato, misura elapsed/child maxrss, processo figlio con
  ambiente ripulito da KEY/TOKEN/SECRET/PASSWORD/AUTH/CREDENTIAL e
  solo le variabili nominate dalla fonte unica 600 (valori mai
  stampati/loggati), outcome privacy-safe ledger Fase92 route
  `dsh_shadow` (nuova, solo PUBLIC come free_public).
- `scripts/fang-dsh-shadow plan|admit|run-headless`.
- Catalogo tool 76→78: `dsh-launcher-headless` opt_in L3 classe C
  (gate operator connect), `dsh-agent-acp` shadow L2 classe B; entrambi
  PUBLIC only, RAM dichiarata 350MB, owner `dsh-harness`.
  Partizione A32/B12/C19/D15 = 78.
- Componenti 62→63: `dsh-harness` shadow.
- Cohesion docs 80–149, test Fase149 in CI.

Non fatti, per decisione doc147: external-consent credenziali,
install-bundle/pnpm, plugin import, bridge community, `serve --acp`,
full-access, DSH su INTERNAL/SECRET.

## Esperimenti controllati (task PUBLIC identico)

Task: senza tool/file, solo JSON `{"answer": <numero>}`, 17+25.
Atteso 42. Sandbox cwd `/tmp/dsh-shadow-public`.

| Canale | Esito | Latenza | RAM maxrss | Token/costo |
|---|---|---|---|---|
| Nativo CodeWhale Flash/low no-tools | PASS 42 | wall 5,99s | 199MB | miss 5.449, hit 896, out 8, reasoning 1, ~0,00083 USD |
| E1 launcher DSH headless Flash | PASS 42 | 10,37s | 239MB | usage UNKNOWN (launcher non espone), costo non dimostrato |
| E2 `--agent dsh` ACP | FAIL/BLOCKED credenziale | 15,6–17,2s | 253–257MB | nessun token modello dimostrato |

Dettagli dimostrati:

1. Connect headless Flash dalla sandbox: overlay/receipt 600 in
   `~/.codewhale/integrations/dsh/`, nessuna chiave scritta, reasoning
   DSH non mappato per route pi-ai (nessun effort inviato; con Pro
   nativo sarebbe `high` da `low`, costo nascosto). Stato senza
   `--model deepseek-v4-flash`: `stale-config`, launch rifiutato:
   overlay pinnato al modello, drift dichiarato, non silenzioso.
2. Primo launch senza env: FAIL `MISSING_CREDENTIAL` route
   `codewhale-deepseek`: `DEEPSEEK_API_KEY` non risolta da
   `$DSH_HOME/.credentials.yaml` per la route pi-ai. Risolto solo dal
   loader governance che passa la singola variabile nominata al
   processo figlio (least-privilege, come fang-mcp-run).
3. E1 via `fang-dsh-shadow run-headless`: admission admit (budget RAM
   dinamico 886MB, heavy 350MB), exit 0, risposta 42 corretta,
   reasoning DSH stampato dopo la risposta, nessun file in sandbox,
   nessun processo residuo, outcome ledger id 12.
4. E2 ACP: `--model deepseek-v4-flash` rifiutato ("agent no longer
   offers"); senza modello, route `deepseek-official` senza API key
   nel credentials service DSH, anche con `DEEPSEEK_API_KEY` in env
   del client (non propagata/sanitizzata verso il subprocess ACP).
   Outcome fail registrato id 13. Sblocco richiederebbe scrivere la
   chiave nel credentials service DSH o external-consent: entrambi
   fuori gate Fase149, non fatti.
5. Rollback eseguito e verificato: `integrations dsh remove --yes`
   rimuove overlay, receipt history resta 600, stato torna
   `detected`, overlay assente, `~/.dsh` intatto (profilo headless
   creato da DSH al primo launch resta, suo comportamento documentato),
   nessun processo residuo.

## Verdetto

DSH entra come capability governata shadow/opt-in, non come canale
live: E1 funziona ma è più lento del nativo (10,4s vs 6,0s), usa più
RAM (239 vs 199MB) e soprattutto non espone usage token, quindi
costo/budget restano UNKNOWN: buco di governance non chiuso. E2 ACP
bloccato su credenziale. Nessun beneficio dimostrato su questo task;
campione n=1 per canale, nessuna conclusione generale.

Promozione solo con: usage/costo DSH dentro outcome/budget, A/B
≥25 campioni/variante task PUBLIC reali, zero critici, beneficio
qualità/costo misurato, gate operator. Fino ad allora: PUBLIC only,
one-shot, connect solo gate operator con rollback `remove`, mai
residente/default, INTERNAL/SECRET negati da admission e ledger.

Rollback codice: revert commit Fase149; rollback runtime già eseguito
(remove overlay). Pinning esclusa da commit/push.
