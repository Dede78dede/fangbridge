# OpenFang — stato, archivio, riattivazione (aggiornato 2026-12-22)

## Stato attuale

- `openfang-daemon.service` e `openfang-local.service`: **disabled +
  inactive**, porte 4200/50051 chiuse (verificato 2026-12-22).
- Decisione Fase 6 B+D: guscio spento riattivabile, funzioni sostituite da
  Engram/CodeWhale/meta-router/llm-gateway/sys-core. Nessun caso d'uso
  emerso nelle Fasi 7-49: resta archivio/riferimento architetturale.
- Incidente 2026-12-22: il vecchio self-healing riavviava servizi fermi
  per decisione (OpenFang incluso). Corretto: self-healing ristretto a
  engram-http + fangbridge-idle, servizi rifermati e verificati.
- Dati originali intatti in `~/.openfang` (109 MB, `.env` 600).
- Retention programmata: `~/.openfang` diventa candidato solo dopo
  180 giorni dall'ultimo uso e con archivio presente, grazia 30 giorni
  (v. docs/MANUTENZIONE-RETENTION.md). L'archivio non e' mai candidato.

## Archivio consultabile

`~/backups-fangbridge/openfang-archive-20261221/` (69 MB): tar completo
home, export JSONL redatti (memories 9.925, audit 63.507, agents 36,
sessions 36), schema DB, snapshot. SHA256 riverificati OK 2026-12-22
(`sha256sum -c SHA256SUMS`). Consultazione: grep sui JSONL o sqlite
sola lettura sul DB originale; `fang-memory-search` include l'archivio.

## Riattivazione (solo con caso d'uso nominato)

```bash
systemctl --user enable --now openfang-daemon.service openfang-local.service
ss -tln | grep -E ':(4200|50051) '
```

Attenzione: gli agenti puntano a provider lmstudio-local non
raggiungibile; senza fix config torna un guscio zombie che consuma RAM.
Prima riattivare Ollama/provider reale e verificare un agente end-to-end.

## Ripristino da archivio

```bash
cd ~ && tar -xzf ~/backups-fangbridge/openfang-archive-20261221/openfang-home.tar.gz
chmod 600 ~/.openfang/.env
```

## Eliminazione definitiva

Solo decisione esplicita operator dopo osservazione; la retention
programmata sopra e' il percorso approvato, con grazia e manifest.
