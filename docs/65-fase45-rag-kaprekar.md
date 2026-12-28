# Fase 45 — RAG simbolico Kaprekar FTS5+simboli

Data: 22 dicembre 2026, notte. Base: roadmap report 51 (Fase 45:
"RAG simbolico Kaprekar FTS5+simboli, vettori solo se battono
baseline; recall@5 >=80%, citazioni/stato epistemico; indice
read-only"), Fase 44 commit `17da659`, working tree pulito
all'avvio, RAM disponibile ~337 MB all'avvio e ~220-288 MB durante
(Chrome attivo, swap pieno: sequenza singola, `nice`, nessun carico
parallelo), nessuna sessione CodeWhale pesante al check.
**Nessun push in questa delega**: push a conclusione Fase 45 gestito
dall'orchestratore dopo verifica repo PRIVATE e sicurezza remote
(§6).

## 1. Analisi preliminare (evidenza)

- **Corpus reale disponibile**: `~/kaprekar1` (HEAD locale
  `211b973`), archivio strutturato F4.6
  `kaprekar_archive_0.3.0.json` (86 KB: 18 definizioni, 12 teoremi,
  4 corollari, 8 ipotesi, 6 assunzioni, 6 metriche, 8 tabelle,
  19 connessioni, 40 riferimenti, 8 direzioni future; ogni entry con
  `status`, `proof_status`, `source_ids`, `tags`) + 45 Markdown in
  `docs/` (560 KB). Regola epistemica del corpus stesso: `verified`
  su riferimento = metadato bibliografico controllato, non prova di
  ogni teorema; leggere sempre status/proof_status/fonti insieme.
- **Selezione dichiarata nel manifest**: inclusi README,
  `docs/*.md`, `docs/archive/*.md`, `docs/frontier/*.md` + archivio
  0.3.0 (18 file); esclusi motivati `docs/history/` (superati),
  `docs/conversazioni/` (schede derivate da chat, stato non
  etichettato per chunk), `source-artifact/` (generati), archivio
  0.2.0 seed duplicato. Ri-inclusione solo con etichettatura.
- **Vettori**: `sqlite-vec` assente (estensione `vec0` non caricabile,
  modulo assente), runtime ONNX assente nel python di sistema
  (modello MiniLM 87 MB presente ma non leggero), RAM critica.
  Installare stack vettoriale ora violerebbe "leggero". Baseline
  prima, come da roadmap; scarto/riattivazione in REGISTRO-SCARTI
  e ADR 0014.
- FTS5 disponibile (SQLite 3.46.1). Profilo matematica: 5 server,
  catalogo 118, trigger generico Kaprekar calcolo 0,90.

## 2. Implementazione (reversibile, stdlib-only)

- `src/fangbridge/utils/kaprekar_rag.py`: manifest con SHA256 per
  file + aggregato (snapshot committato
  `evals/kaprekar_rag_manifest.json`, aggregato
  `7f888092364576e4...`); chunk per entry archivio (unita'
  teorema/formula) e per heading Markdown (split paragrafi ~1600
  caratteri, heading path + righe); indice FTS5 in memoria
  (corpus mai scritto, `PRAGMA query_only`), BM25 pesato
  titolo/simboli/body normalizzato 0-10 + boost dichiarati
  (simboli esatti, titolo, kind, ID esatto); simboli = ID e parti,
  costanti, `mu_1`, formule/backtick, acronimi, greche; stemming
  leggero italiano; filtri kind/epistemic_status; limit 1..20.
- **Citazioni/stato sempre**: ogni risultato con file, chunk_id,
  sezione/heading, righe (Markdown) o `source_ids` risolti in
  riferimenti con loro status (archivio), `epistemic_status` e
  `proof_status`. Markdown = `unclassified_document_text` /
  `not_stated_in_chunk`, mai promosso per inferenza. Retrieval
  soltanto, nessuna generazione/sintesi.
- 253 chunk: 129 archivio + 124 documento; per stato: verified 73,
  claimed 20, speculative 19, reproducible 7, unverified 8,
  historical 2, unclassified 124. Build indice ~0,4 s sotto carico.
- MCP `mcp-servers/fangbridge_kaprekar_rag.py` (3 tool:
  status/search/manifest, boilerplate `fang_mcp_common`), CLI
  `scripts/fang-kaprekar-rag status|manifest|search|eval`
  (eval exit 2 sotto gate), override corpus
  `FANGBRIDGE_KAPREKAR_CORPUS`, corpus assente =
  `corpus_unavailable` onesto.
- Config reali: profilo matematica 5->6 server (attivo, env vuota),
  catalogo 118->119 (disabled convention), backup in
  `~/backups-fangbridge/fase45-20261222/`. Trigger meta-router:
  retrieval specifico 0,96 (corpus/archivio/RAG Kaprekar,
  Kaprekar+teorema/definizione/fonte/citazione/stato epistemico)
  prima del generico calcolo 0,90+hits; verificato su 4 prompt
  discriminanti (retrieval->RAG, orbita->SymPy, dimostra->prova).
  Log proposte reali non toccati (HOME isolata nei test trigger).
- Registri: COESIONE, MATRICE-COERENZA, DECISIONS, REGISTRO-SCARTI,
  ROADMAP-INTEGRAZIONI-APPROVATE, TRIGGER-META-ROUTER, evals/README,
  ADR 0014 + indice, CI subset + test Fase 45, TEST_REGISTRY.
- Rollback: rimozione server da profilo/catalogo (backup sopra) +
  revert commit; corpus intatto per design (hash aggregato uguale
  prima/dopo ricerche, test dedicato).

## 3. Gate recall@5 (verdetto onesto)

Dataset `evals/kaprekar_rag_queries.json`: 30 query
authored-by-agent dichiarate (bias: parafrasi da titoli/statement
archivio, acceptable chunk dichiarati), **non** query reali di
operator. Su local-host, corpus reale:

| Variante | Recall@5 | Miss | Latenza |
|---|---|---|---|
| FTS5 plain | 29/30 = 0,9667 | q08 definizione routine | ~7,7 ms/query |
| **FTS5+simboli (adottata)** | **29/30 = 0,9667** | q20 DEF-KSG (titolo inglese vs query italiana) | ~15,3 ms/query |

**Gate roadmap superato** (>=0,80) con margine, ma i simboli non
battono il plain in recall su questo set (miss diversi): il loro
valore dimostrato e' su query esatte ID/costante (q30/q26/q01) e
nella citazione, non un guadagno recall generale. Dichiarato, non
gonfiato; nessuna over-tuning per il 30/30. Vettori quindi non
necessari e non dimostrati migliori: non adottati (ADR 0014).
Verifica piena residua: query reali operator/shadow mode.

## 4. Verifica

- `scripts/fang-kaprekar-rag eval` su local-host: passed, exit 0 (tabella
  sopra); status/manifest coerenti con snapshot committato.
- Contract profilo matematica: **6/6 pass** (nuovo server 3 tool);
  chiamata MCP reale `kaprekar_rag_search` via stdio: top
  THM-4DIGIT-6174 con citazione/stato.
- `tests/test_fase45_kaprekar_rag.py`: **8 passed** (manifest/stati,
  citazioni sempre, filtri, validazione/corpus assente, stem/simboli,
  gate reale + corpus intatto hash, MCP/CLI, coerenza
  profilo/catalogo/trigger/registro, snapshot manifest).
- Ruff pulito sui file di fase (meta-router: 31 errori preesistenti
  fuori dal diff trigger, non toccati).
- Subset CI 37 file: **309 passed, 7 skipped** (301 Fase 44 + 8
  Fase 45; primo run 307+2 fail integrazione corretti: invariante
  profilo Fase 32 aggiornata al nuovo server, formato ADR 0014
  allineato al template). Run in background `nice` su local-host: il primo
  tentativo foreground ha saturato SSH/RAM (~15 min irraggiungibile,
  Chrome attivo/swap pieno), poi recuperato senza danni.

## 5. Blocchi, residui, checkpoint push

- **Sicurezza remote (checkpoint orchestratore, valore mai letto)**:
  `origin` e' https github.com con credenziale embedded come
  userinfo (password assente: token come username), nessun
  credential helper, nessun insteadof. Alternative verificate senza
  esporre valori: `gh` presente e loggato via keyring (protocollo
  https), 1 chiave SSH pubblica utente presente. Prima del push:
  rotazione credenziale embedded (plaintext in `.git/config`),
  rimozione da URL, auth via `gh auth setup-git`/helper o remote
  SSH, riverifica repo PRIVATE, poi push. Nessun push qui.
- Residui: dataset authored (query reali/shadow da fare); q20
  titolo inglese/KSG; chunk Markdown unclassified (124/253) finche'
  il corpus non etichetta; trigger confidenza 0,96 tarata sulla
  meccanica hits del meta-router (specificita' dichiarata).
- Checkpoint Task Observer di fase da registrare lato
  orchestratore (subagenti solo report).
- Commit locale con scan segreti, nessun push. Copia PC:
  `docs/65-fase45-rag-kaprekar.md` nel repo.
