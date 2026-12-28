# Contributing

Thanks for your interest. FangBridge is a personal experimental project;
contributions are welcome but reviewed on a best-effort basis, and the
maintainer may decline changes that grow the resident footprint, add
always-on services, or weaken data-class/budget gates.

## Ground rules

- **No secrets, ever.** No credentials, tokens, personal data, home
  network details or runtime state in code, tests, fixtures or issues.
  Fixtures must be synthetic; provider keys come from the local
  environment only.
- **Data classes are load-bearing.** Secret-bearing work never goes to
  web/free/third-party routes; internal data never to free/public-only
  providers. Changes touching routing must keep those gates fail-closed.
- **Shadow first.** New capabilities start shadow/opt-in behind the
  capability atlas/broker, with limits (RAM, schema, trust, failure
  modes) on their card. Promotion needs measured outcomes, not vibes.
- **Modest hardware.** Resident memory and token cost are design
  constraints, not afterthoughts. Prefer lazy, one-shot, unloadable
  components over daemons.
- **Tests.** Add or update tests for behavior changes; the suite must run
  without secrets or personal paths. Derive expected counts from catalogs
  instead of hardcoding them.

## Development

```bash
python -m pip install -r requirements-dev.lock
PYTHONPATH=src:mcp-servers:hooks python -m pytest tests/ -q -p no:cacheprovider
mypy src/fangbridge --ignore-missing-imports
```

CI (`.github/workflows/ci.yml`) runs the hermetic subset, packaging
smoke test, coverage subset and mypy on Python 3.12/3.13 with a read-only
token and SHA-pinned actions.

## License of contributions

FangBridge is licensed under the Apache License, Version 2.0
(see `LICENSE` and `NOTICE`; copyright 2026 Andrea). Unless you
explicitly state otherwise, any contribution intentionally submitted for
inclusion in this project is submitted under the terms of that license,
without additional terms or conditions (Apache-2.0, Section 5).
