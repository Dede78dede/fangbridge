"""Contract test live opt-in Fase 51 (separato da CI).

- ``test_smoke_fase51_opt_in``: esegue ``scripts/fang-fase51-smoke`` SOLO con
  ``FANG_FASE51_SMOKE=1``. Fuori CI di default. Verifica solo exit code: i
  dettagli (status/latenza/Neurons) restano nel ledger, mai in output pytest.
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


@pytest.mark.skipif(
    not os.environ.get("FANG_FASE51_SMOKE"),
    reason="smoke live opt-in (FANG_FASE51_SMOKE=1), fuori CI")
def test_smoke_fase51_opt_in() -> None:
    env = dict(os.environ)
    r = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "fang-fase51-smoke")],
        capture_output=True, text=True, env=env, timeout=120)
    assert r.returncode == 0, f"smoke Fase 51 fallito:\n{r.stdout}\n{r.stderr}"
