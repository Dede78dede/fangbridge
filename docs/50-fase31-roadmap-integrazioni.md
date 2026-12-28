# Fase 31 roadmap integrazioni approvate e primo lotto RTK/Context7

Data: 21 dicembre 2026.

Approvate da operator: RTK+Context7, SymPy, Lean, Task Observer, Serena, DSPy/RAG, Promptfoo, Bubblewrap, Z3, Hypothesis, OpenTelemetry schema, marimo, OR-Tools CP-SAT, llama.cpp benchmark. Esclusi per ora music21/pretty_midi e calcolatore ceramico.

## Roadmap e baseline

Roadmap integrata sequenziale e schede esperimento con soglie definite prima, metriche, sicurezza e rollback preparate per `docs/ROADMAP-INTEGRAZIONI-APPROVATE.md` e `docs/esperimenti/README.md` su local-host.

Baseline output shell campione repo: git status 0 byte, git log --oneline -20 1433 byte, git diff --stat HEAD~1 188 byte, ls docs 1414 byte.

## RTK

Edizione OSS Apache-2.0 v1.4.0 pinnata. Binario ufficiale x86_64 musl scaricato con checksum verificato ma incompatibile con CPU local-host senza AVX: `Illegal instruction`. Build sorgente generica `--no-default-features` con `target-cpu=x86-64` avviata ma fermata perché troppo pesante per local-host/session CodeWhale attiva; binario incompatibile rimosso, rollback completo. Blocco RTK registrato: serve build generica fuori local-host o finestra dedicata. Uso previsto solo esplicito allowlist, telemetria off, recall non abilitato, nessun hook CodeWhale.

Commit locale solo file nostri: `01c0a2a`, scan segreti pulito, avanti 1 su origin, nessun push.

## Context7

Chiave `CONTEXT7_API_KEY` assente dalla fonte unica segreti: integrazione non attivata, blocco registrato. Attivazione futura: operator crea chiave free, la inserisce nella fonte unica, server nel profilo web opt-in tramite wrapper segreti con variabile nominata, query minimizzate e trigger libreria/versione/API.

## Vincoli rispettati

Git status verificato prima; sessione CodeWhale attiva operator non disturbata; nessun file utente toccato; nessun push.
