#!/bin/bash
# Wrapper Fase 40 (ADR 0010): generatore stdlib, nessuna installazione.
# Il vecchio script installava cyclonedx-py con pip a runtime: rimosso.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 scripts/generate_sbom.py "$@"
