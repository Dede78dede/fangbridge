# Third-party notices

This snapshot does not vendor third-party source code. Python, Rust and
Lean dependencies are referenced by name/version in `pyproject.toml`,
`requirements*.lock`, `rust-dbus-bridge/Cargo.toml`/`Cargo.lock` and
`lean-minimal/lakefile.toml`, and are obtained by the user from their
upstream distributors under their own licenses.

Third-party skills and playbooks from the operational setup are excluded
from this snapshot. The only included skill,
`skills/fangbridge-metarouter/SKILL.md`, is part of this project.

External services and provider APIs referenced in code/config (model
providers, search, formal-math services) are trademarks/services of their
respective owners; naming them for interoperability does not imply
endorsement. Their use is governed by their own terms.

The project's own code is licensed under the Apache License, Version 2.0
(see `LICENSE` and `NOTICE`); that license does not relicense any
third-party dependency or external service named above.
