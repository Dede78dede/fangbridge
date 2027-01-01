# FangBridge

FangBridge is a personal, experimental operating layer for LLM coding
agents. It sits around an agent (CodeWhale in the author's setup) and adds
MCP tools, a capability atlas with a single activation broker, a
meta-router across model providers, safety and budget hooks, a lazy
executor with RAM admission control, and local memory/retrieval — designed
to stay usable on modest hardware and inside a limited token budget,
mixing free and paid provider tiers.

It is a personal project, not a supported product. Interfaces change
without notice and some components assume the author's setup; expect to
adapt them.

## What this repository contains

This is a curated public snapshot built by allowlist from a private
operational repository (which stays private). It contains the Python core
(`src/fangbridge`), MCP servers (`mcp-servers/`), operator scripts
(`scripts/fang-*`), hooks, demo plugins, configuration templates and
catalogs (`config/`), phase/design documents (`docs/`), core agent
instructions (`instructions/`), the light meta-router skill
(`skills/fangbridge-metarouter`), small Lean/Rust subprojects, and the
test suite (`tests/`).

It does **not** contain the operational history, credentials, databases,
memory/transcripts, runtime state, logs, backups, personal operations
scripts, home-network documents, or third-party skills/playbooks.
Personal identifiers from the operational setup have been generalized to
neutral operator terms, and credential-pattern literals in tests/scripts
replaced with placeholders.

## Architecture in brief

- **Capability Atlas + broker** — the repository contains a capability
  index and an explicit broker workflow for discovery and on-demand use
  (`scripts/fang-capability`).
- **Meta-router** — the repository contains routing code/design for
  providers and models by cost, data class and free-tier availability.
- **Lazy executor + RAM manager** — the repository contains a candidate
  one-shot execution path with state, data-class, trust, RAM and concurrency
  admission controls.
- **Safety and budget hooks** — token/cost budgets, data-class gates,
  outcome recording. Interactive sessions are persistent; hard caps apply
  only to headless wrapper runs the operator controls.
- **Local memory** — SQLite FTS5 full-text retrieval by default (offline,
  internal-safe); external embeddings only as an explicit public-data
  option.

The feature summaries above describe repository code/design, not an active
or universally available runtime. The component registry marks
`capability-atlas`, `meta-router`, `lazy-executor`, and `ram-manager` as
`shadow`. See [catalog status](docs/CATALOG-STATUS.md) for current registry
counts and state definitions, and [architecture](docs/ARCHITECTURE.md) for
component-level limits.

Measured on the author's setup: output/report token saving and resident
RAM control are demonstrated; a universal input-token saving or general
quality superiority over the bare agent is **not** claimed.

## Quick start

Requires Python 3.12+ (CI runs 3.12/3.13/3.14). The core package is
standard-library only; optional integrations are extras.
Run these commands from the repository root. The editable install provides
the core `fangbridge` package; MCP servers and hooks remain repository-local,
so the test command exposes them with `PYTHONPATH`. The wheel contains the
core `fangbridge` Python package, not those repository-local components.

```bash
python -m pip install -e .            # core package
python -m pip install -r requirements-dev.lock   # dev/test tools (pinned)
tmp_home="$(mktemp -d)"
trap 'rm -rf "$tmp_home"' EXIT
unset FANGBRIDGE_RUN_NETWORK_INTEGRATION FANGBRIDGE_RUN_PROVIDER_INTEGRATION FANG_ENGRAM_BRIDGE_FULL
HOME="$tmp_home" PYTHONPATH=src:mcp-servers:hooks python -m pytest tests/ -q -rxX -p no:cacheprovider
```

This runs the complete public test tree with a temporary `HOME`, network/provider
opt-ins cleared, and skip/xfail reasons displayed.
Tests requiring local deployment resources skip with an explicit reason when
those resources are absent. Network and provider gateway checks are separated
under `tests/network_integration/` and `tests/provider_integration/`; they are
excluded unless their respective `FANGBRIDGE_RUN_NETWORK_INTEGRATION=1` or
`FANGBRIDGE_RUN_PROVIDER_INTEGRATION=1` opt-in is set. See
[`docs/QUICKSTART-TEST-CLASSIFICATION.md`](docs/QUICKSTART-TEST-CLASSIFICATION.md)
for the offline and deployment test boundaries. CI uses curated gate/coverage
selections rather than this entire suite. Provider keys, when needed, come
only from your local environment or secret store — never commit them.
`.env.example` lists the variable names the code looks for, with placeholders.

Useful entry points:

```bash
scripts/fang-capability list          # capability atlas (paginated)
scripts/fang-capability search <q>    # max-3 capability cards
scripts/fang-discover audit           # discovery/cohesion audit
scripts/fang-cohesion-check           # catalog/component cohesion check
scripts/fang-leak-scan --all          # secret-pattern gate over the tree
```

## Security

FangBridge includes components that execute local actions (executor,
hooks, tool activation). Treat it as code with access to your machine:
read `SECURITY.md`, review what you enable, and do not run it on data or
environments you are not willing to expose to the configured agent and
providers. Full-access modes are explicit, operator-configured opt-ins;
they never override data-class rules for secrets.

## License

Copyright 2026 Andrea.

Licensed under the Apache License, Version 2.0 (SPDX: `Apache-2.0`;
the "License"); you may
not use this project except in compliance with the License. You may obtain
a copy of the License at <http://www.apache.org/licenses/LICENSE-2.0>.

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See
[`LICENSE`](LICENSE) for the full text and [`NOTICE`](NOTICE) for the
attribution notice. Third-party dependencies and external services remain
under their own terms; see `THIRD_PARTY_NOTICES.md`.

## Contributing

See `CONTRIBUTING.md`. Security reports: see `SECURITY.md`.
Third-party material: see `THIRD_PARTY_NOTICES.md`.
