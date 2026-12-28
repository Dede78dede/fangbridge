#!/usr/bin/env bash
# Ricerca archivio OpenFang consultabile (memories/audit JSONL). Uso: openfang-search.sh "termine"
set -euo pipefail
ARCH="$HOME/backups-fangbridge/openfang-archive-20261221"
[ $# -ge 1 ] || { echo "uso: $0 termine" >&2; exit 2; }
grep -i -- "$1" "$ARCH"/*.jsonl 2>/dev/null | head -50 || echo "nessun risultato"
