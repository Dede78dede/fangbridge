# 213 — Fase0 letterali e permessi (doc212)

Data: 2026-12-28. HEAD privato prima: fdea36a. Valori mai mostrati:
inventario solo path/riga/tipo/lunghezza/fingerprint SHA256[:8].

## Inventario e bonifica HEAD

17 occorrenze, 7 valori distinti pattern-chiave in file tracciati:

| Fingerprint | Tipo | Dove | Coincide con secrets.env | Esito |
|---|---|---|---|---|
| f2f03dc9 | Google | automations enable-firestore/setup-custom-search | sì, FIREBASE_BROWSER_KEY | env via load-secrets.sh, exit se mancante |
| f1010772 | Google | automations gemini-call | no | GEMINI_API_KEY da secrets.env, exit se mancante |
| 6ec6040d | Google | bash-integration, tests critical/gateway | sì, GEMINI_API_KEY | alias subshell load-secrets; test os.environ |
| 0c4321d3 | sk- len35 | bash-integration fg-gateway/fg-token | no | DEEPSEEK_API_KEY da secrets.env in subshell alias |
| 9e5cee4f | sk- len73 | bash-integration fg-gateway/fg-token | sì, OPENROUTER_API_KEY | idem subshell |
| 030eca5d | Google | tests/test_batch1 | no | os.environ.get GEMINI_API_KEY |
| 3631b5f1 | sk- len27 | tests/test_free_pool canarino | no, fixture | canarino corto suffix18: sanitize lo cattura (>=16), pattern leak (>=20) no |

Nessun valore nuovo aggiunto a secrets.env: i 3 non coincidenti
(f1010772, 0c4321d3, 030eca5d) sono trattati come vecchi/non correnti
finché operator decide diversamente. Rotazione: solo decisione operator
(storia privata mai pubblicata così com'è; pubblico già pulito e
verificato doc198/199). Nessuna storia riscritta.

## Permessi 600

- Già 600: secrets.env e backup in ~/.config/fangbridge, CodeWhale
  secrets.json, Desktop DeepSeek Key e key deepseek/*, config.toml
  (api_key vuote, resta tracciato).
- Chiusi a 600 (29 file): secrets.env.bak in repo, data/google_token.pickle,
  data/credentials.enc, logs/secret-access.jsonl, secrets/secrets.json,
  composer_history*, config.toml backup, private pem KDE/GSConnect/
  Syncthing, chiavi in Archivio Backup-Redmi e staging, token harness,
  file untracked runtime/artifacts/mutants con hit pattern.
- Symlink .env/secrets.env -> fonte 600: modo symlink irrilevante.

## Residui dichiarati

- Storia Git privata contiene ancora i letterali (come .env storica):
  repo originale mai pubblico; snapshot solo da HEAD bonificato.
- File untracked runtime/history/artifacts contengono hit storici:
  ora 600, non editati (memoria operativa), cancellazione solo gate operator.
- mutants/ copie generate stale con hit: 600, rigenerazione/cancellazione
  fuori Fase0.

## Verifica

- Scan pattern tracciati: 0 hit. fang-leak-scan --all: scanned=1400 hits=0.
- bash -n script/alias OK; py_compile test OK; pytest canary/sanitize 2 passed.
- load-secrets: DEEPSEEK/GEMINI/OPENROUTER/FIREBASE presenti (solo lunghezze).
- Backup pre-modifica 700/600 in ~/backups-fangbridge/fase0-letterali-*
  con MANIFEST.sha256; rollback = ripristino file da backup.
- docs/local-network-monitor.md dirty esclusa da commit/push, come sempre.
