# Changelog

Curated for the public snapshot. The full operational history stays in
the private repository; phase/design documents are under `docs/`.

## Unreleased — curated sync candidate, phase 254 (2026-12-29)

- Batch C system hardening (phase 254): android module has no
  remote-shell tool; adb/KDE Connect/Bluetooth/Syncthing commands
  are fixed argv with validated device, package filter,
  coordinates, destination, command id, MAC and backup path,
  multiple devices fail closed, typing restricted to a declared
  safe charset, Syncthing key only from env or the owner-only
  secrets source with a declared CLI fallback when absent;
  mypy system baseline lowered 200/16 to 166/15, negative
  injection and path-traversal tests added.

## Unreleased — curated sync candidate, phase 253 (2026-12-29)

- Batch B system hardening (phase 253): os/diag modules argv-only
  with validated unit names, restart restricted to fangbridge-*
  user units, clamped limits, unprivileged UFW/AppArmor status and
  no embedded escalation; MCP diagnostics metadata-only with
  700/600 log modes; baselines lowered to measured counts,
  negative injection tests added.

## Unreleased — curated sync candidate, phase 252 (2026-12-29)

- Batch A system hardening (phase 252): dbus/chrome modules argv-only
  with validated inputs and session-bus default, Chrome lifecycle via
  /proc and per-pid signals, governance ratchet fail-closed and
  catalog-status resolution fixed; baselines lowered to measured
  counts, negative injection tests added.

## Unreleased — curated sync candidate, phases 248-251 (2026-12-29)

- Credential hotfix (phase 251): removed embedded sudo password and
  literal Syncthing API-key header, auth/JWT fail-closed defaults,
  generic credential patterns in the leak scanner with negative tests.
  History note: earlier public trees contained the embedded patterns;
  rotation of any still-valid credential is the operator's action.
- Monty sandbox code-mode shadow (phase 250) and reverse-API
  quarantine registry entries (phases 248-249 analysis).

## Unreleased — curated sync candidate, phase 247 (2026-12-28)

- Deterministic web sanitization (phase 247): strip hidden/script
  content, injection scan, untrusted-data delimiting, quarantine on
  high findings, no agent bypass; integrated in Crawl4AI shadow.
- Approved serial evening queue (phase 247): operator-approved tasks
  only, one running, separate branch, morning report, manual merge,
  no push/deploy/external actions, no daemon.
- Discard/observe registry updated (FreeLLMAPI, FireClaw-MoJo,
  Firecrawl self-host discarded; Sleepytoken/DroidPod/FireClaw-proxy
  observe gated).

## Unreleased — curated sync candidate, phases 241-246 (2026-12-28)

- Read-only WebUI control plane, loopback only (phase 242): GET-only,
  token auth, no POST/chat/exec, legacy webui stays excluded.
- Public-APIs catalog snapshot in offline quarantine (phase 243):
  pinned, hashed, FTS index, no automatic calls, per-item gate.
- External tools shadow gated (phase 245): Browser Use run blocked
  (sandbox unproven), Crawl4AI and Stirling PDF opt-in one-shot.
- Paired outcomes + Runtime API read-only probe (phase 246): no
  promotion (latency/RAM regressions declared), GET allowlist only.

## Unreleased — curated sync candidate, phases 238-240 (2026-12-28)

- New shadow PUBLIC providers integrated (phase 238) and Munito live
  eval recorded (phase 239): shadow only, no default/live promotion,
  no credentials or account data synced.
- System MCP hardening (phase 240): apt/hands/ssh argv-only, sudo
  password via stdin only, package/service/host validation, SSH
  accept-new host keys, quoted remote arguments; risk-map ratchet
  lowered (shell_true modules 36->33, E722 203->181, S602 122->111).
- CI test batch 4: 14 hermetic behavior files added to gate+coverage
  (manifest regenerated on candidate; nightly manual-only unchanged).

## Unreleased — curated sync candidate, phases 202-230 (2026-12-28)

- Lane allocator with promoted PUBLIC/INTERNAL cells, capability
  passport, unified ledger, Atlas disk cache, CI test manifest and
  nightly/test-select tooling (nightly workflow manual-only,
  schedule pending operator choice),
  MCP risk map, Python 3.12-3.14 matrix, footprint/safe-mode,
  governance/KPI and living docs, observable resident budget.
- Third-party attribution corrected: vendored htmx 1.9.12 under
  Zero-Clause BSD (0BSD) in `THIRD_PARTY_NOTICES.md`; complete
  deterministic SBOM (dev lock, extras, Rust crates, CI actions,
  Lean toolchain, vendored htmx).
- Provider discards registered (AirLLM, Sarashina); no credentials,
  runtime state, ledger/raw outcomes, account balances, home-network
  documents, third-party skills or personal automations synced.

## Unreleased — public snapshot candidate (2026-12-28)

- First curated public candidate built by allowlist from the private
  operational repository at a frozen commit: Python core, MCP servers,
  operator scripts, hooks, demo plugins, config templates/catalogs,
  phase/design docs, core instructions, light meta-router skill,
  Lean/Rust subprojects and tests.
- Personal identifiers generalized to neutral operator terms;
  credential-pattern literals in tests/scripts replaced with
  placeholders; personal ops scripts, home-network documents, data,
  runtime state and third-party skills excluded.
- Licensed under the Apache License, Version 2.0 (copyright 2026 Andrea);
  see `LICENSE` and `NOTICE`.
