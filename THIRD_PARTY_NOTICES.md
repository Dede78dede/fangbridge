# Third-party notices

## Vendored code

This repository vendors exactly one third-party file:

- `src/fangbridge/webui/static/htmx.min.js` — **htmx 1.9.12**
  (https://htmx.org, https://github.com/bigskysoftware/htmx),
  minified release, included unmodified for the opt-in WebUI.
  htmx 1.9.12 is distributed under the **Zero-Clause BSD (0BSD)**
  license (htmx moved from BSD 2-Clause to 0BSD in 1.9.11). 0BSD imposes
  no attribution requirement; this notice is kept for provenance
  transparency because minification strips the upstream header.

  ```
  Zero-Clause BSD
  =============

  Permission to use, copy, modify, and/or distribute this software for
  any purpose with or without fee is hereby granted.

  THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL
  WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED
  WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE
  AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL
  DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR
  PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR OTHER
  TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
  PERFORMANCE OF THIS SOFTWARE.
  ```

No other third-party source code is vendored. In particular, third-party
skills and playbooks from the operational setup are excluded; the only
included skill, `skills/fangbridge-metarouter/SKILL.md`, is part of this
project.

## Referenced dependencies (not vendored)

Python, Rust and Lean dependencies are referenced by name/version in
`pyproject.toml`, `requirements.lock` (runtime: empty by design, the core
is stdlib-only), `requirements-dev.lock`, `rust-dbus-bridge/Cargo.toml` /
`Cargo.lock` and `lean-minimal/lakefile.toml`, and are obtained by the
user from their upstream distributors under their own licenses. The full
component inventory is generated deterministically in `sbom.json` by
`scripts/generate_sbom.py` (runtime + dev + extras + Rust crates +
vendored htmx + CI actions + Lean toolchain).

One optional extra deserves an explicit note: `python-telegram-bot`
(extra `telegram`, dynamically imported, never vendored or bundled) is
distributed upstream under **LGPL-3.0**. Using it as an installed library
does not relicense this project; redistributing a bundle that includes it
would need to honour LGPL-3.0 for that component.

## External services

External services and provider APIs referenced in code/config (model
providers, search, formal-math services) are trademarks/services of their
respective owners; naming them for interoperability does not imply
endorsement. Their use is governed by their own terms.

## Project license

The project's own code is licensed as stated in `LICENSE` (and `NOTICE`
where present); that license does not relicense any third-party component
or external service named above.
