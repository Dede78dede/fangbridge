# Fase251 — Credential hotfix e audit password esposte

Data: 2026-12-29. Autorizzazione operator: hotfix + audit completo +
sync pubblico. Nessun valore segreto in questo documento.

## Cosa era esposto (validita non provata, mai testata)

| Tipo | File | Occorrenze | Superficie |
|---|---|---|---|
| Password sudo in `echo ... \| sudo -S` | `mcp-servers/fangbridge_error_boundary.py` | 3 | privata + pubblica + storia pubblica |
| Password sudo in `echo ... \| sudo -S` | `mcp-servers/fangbridge_sentinel.py` | 2 | privata + pubblica + storia pubblica |
| Password sudo in `echo ... \| sudo -S` | `automations/phaseA-exec.sh` | 5 | solo privata tracked |
| Chiave Syncthing literal in header API | `mcp-servers/fangbridge_android.py` | 2 | privata + pubblica + storia pubblica |
| Default debole segreto JWT (`FB_SECRET` env default) | `mcp-servers/fangbridge_auth.py` | 1 | privata + pubblica + storia pubblica |
| Ruolo default admin in create_key | `mcp-servers/fangbridge_auth.py` | 1 | privata + pubblica |
| Chiave API prevedibile da timestamp | `mcp-servers/fangbridge_auth.py` | 1 | privata + pubblica |
| Esempio DB URL con password debole | `data/playbooks/django-security.md` | 1 | solo privata (esempio doc) |

Storia pubblica: il pattern sudo era presente dal primo snapshot
pubblico (7 occorrenze in 3 file, inclusa `fangbridge_apt.py` poi
bonificata in Fase240) e in ogni sync successivo (5 occorrenze in
2 file da candidate-240 in poi). La rimozione da HEAD non cancella
storia, clone o cache: **se le credenziali sono ancora valide, la
rotazione da parte di operator e l'unica chiusura reale**. Nessuna
riscrittura della storia pubblica senza ulteriore gate operator.

## Audit completo (conteggi, classi)

Scan generico su repo privato tracked (1.502 file) e candidato
pubblico (1.254 file): provider key shape 0, private key 0, JWT
literal 0, URL basic-auth reali 0, Wi-Fi PSK 0. Le altre righe
"reale-probabile" sono state triate come falsi positivi: nomi di
variabile env, enum di classe dato, path, liste di parole chiave,
descrizioni. Fixture sintetiche in tests/ e placeholder in docs
distinti dai segreti reali.

## Hotfix applicato

- error_boundary: cleanup privilegiato fail-closed, gate sudo
  temporaneo operator, nessuna password incorporata.
- sentinel network_recover: `sudo -n` argv senza shell; esito DHCP
  dal returncode reale.
- automations/phaseA-exec.sh: `sudo -n`, rimosso echo password.
- android Syncthing: chiave da env o fonte segreti protetta
  (`~/.config/fangbridge/secrets.env`), processo-only, mai log/modello;
  assente = fallback CLI.
- auth: `FB_SECRET` senza default (env o fonte segreti), JWT
  fail-closed, verifica alg HS256, create_key ruolo default viewer e
  chiave da `secrets.token_urlsafe`, DB chmod 600.
- django playbook: esempio con placeholder.
- `scripts/fang-leak-scan`: pattern generici aggiunti (sudo echo
  pipe, header API key literal, env default credential, URL/DB
  basic-auth, JWT literal) oltre alle shape provider; test negativi
  in `tests/test_fase251_credential_hotfix.py`.

## Azioni che restano ad operator (rotazione)

1. Password sudo/account PC: cambiarla se quella esposta e ancora
   valida; poi il nuovo valore non va mai nel codice.
2. Chiave Syncthing: rigenerarla nella UI Syncthing se ancora valida
   e inserirla come `SYNCTHING_API_KEY` nella fonte segreti 600.
3. `FB_SECRET`: impostarlo nella fonte segreti se auth/JWT serve;
   i JWT firmati col vecchio default debole vanno considerati
   falsificabili e invalidati con il nuovo segreto.
4. Decidere eventuale riscrittura storia pubblica (gate separato).
