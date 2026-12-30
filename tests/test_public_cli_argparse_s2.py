"""Regression tests for public CLI option/positional ordering in Sprint S2."""
from __future__ import annotations

import argparse
import runpy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


class _ParsedCLI(BaseException):
    def __init__(self, method: str, namespace: argparse.Namespace) -> None:
        self.method = method
        self.namespace = namespace


CASES = [
    (
        "scripts/fang-arxiv",
        ["search", "--max-results", "1", "s2-query"],
        {"action": "search", "args": ["s2-query"], "max_results": 1},
    ),
    (
        "scripts/fang-capability",
        ["search", "--limit", "2", "s2-query"],
        {"cmd": "search", "query": "s2-query", "limit": 2},
    ),
    (
        "scripts/fang-discover",
        ["search", "--limit", "2", "s2-query"],
        {"cmd": "search", "query": "s2-query", "limit": 2},
    ),
    (
        "scripts/fang-exa-public",
        ["search", "--num-results", "2", "s2-query"],
        {"action": "search", "args": ["s2-query"], "num_results": 2},
    ),
    (
        "scripts/fang-firecrawl-public",
        ["search", "--limit", "2", "s2-query"],
        {"action": "search", "args": ["s2-query"], "limit": 2},
    ),
    (
        "scripts/fang-gateway-patterns",
        ["fingerprint", "--ram-mb", "2", "s2-path"],
        {"cmd": "fingerprint", "path": "s2-path", "ram_mb": 2},
    ),
    (
        "scripts/fang-lazy-executor",
        ["plan", "--timeout", "2", "s2-query"],
        {"cmd": "plan", "query": "s2-query", "timeout": 2.0},
    ),
    (
        "scripts/fang-lazy-select",
        ["plan", "--limit", "2", "s2-query"],
        {"cmd": "plan", "query": "s2-query", "limit": 2},
    ),
    (
        "scripts/fang-math",
        ["wolfram", "--order", "2", "simplify", "x+y"],
        {"cmd": "wolfram", "action": "simplify", "text": "x+y", "order": 2},
    ),
    (
        "scripts/fang-passport",
        ["show", "--data-class", "public", "s2-id"],
        {"cmd": "show", "id": "s2-id", "data_class": "public"},
    ),
    (
        "scripts/fang-playwright-public",
        ["open", "--timeout", "2", "https://example.invalid"],
        {"action": "open", "args": ["https://example.invalid"], "timeout": 2},
    ),
    (
        "scripts/fang-public-apis",
        ["search", "--limit", "2", "s2-query"],
        {"command": "search", "query": "s2-query", "limit": 2},
    ),
    (
        "scripts/fang-skill-registry",
        ["search", "--root", "s2-root", "s2-query"],
        {"cmd": "search", "query": "s2-query", "root": ["s2-root"]},
    ),
]


@pytest.mark.parametrize(
    ("script", "argv", "expected"),
    CASES,
    ids=[case[0].split("/")[-1] for case in CASES],
)
def test_public_cli_accepts_options_between_positionals(
    monkeypatch: pytest.MonkeyPatch,
    script: str,
    argv: list[str],
    expected: dict[str, object],
) -> None:
    originals = {
        "parse_args": argparse.ArgumentParser.parse_args,
        "parse_intermixed_args": argparse.ArgumentParser.parse_intermixed_args,
    }

    def intercept(method: str):
        original = originals[method]

        def parse(
            parser: argparse.ArgumentParser,
            args: list[str] | None = None,
            namespace: argparse.Namespace | None = None,
        ) -> argparse.Namespace:
            parsed = original(parser, argv, namespace)
            raise _ParsedCLI(method, parsed)

        return parse

    monkeypatch.setattr(
        argparse.ArgumentParser, "parse_args", intercept("parse_args")
    )
    monkeypatch.setattr(
        argparse.ArgumentParser,
        "parse_intermixed_args",
        intercept("parse_intermixed_args"),
    )
    path = ROOT / script
    monkeypatch.setattr(sys, "argv", [str(path)])
    old_path = list(sys.path)
    try:
        with pytest.raises(_ParsedCLI) as captured:
            runpy.run_path(str(path), run_name="__main__")
    finally:
        sys.path[:] = old_path

    for name, value in expected.items():
        assert getattr(captured.value.namespace, name) == value
