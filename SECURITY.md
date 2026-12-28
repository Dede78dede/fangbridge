# Security Policy

## Status

FangBridge is a personal, experimental project. No version is supported
with a maintenance commitment; fixes are best-effort. This public snapshot
is built by allowlist from a private operational repository — that
repository is not public and the author's machine, home network and
provider accounts are not part of this project and are not authorized
test targets.

## Reporting a vulnerability

Use GitHub private vulnerability reporting on this repository once it is
enabled at publication time. Do not include real secrets, credentials or
personal data in a report: describe the problem, the affected path and
the triggering condition, with redacted examples only.

Response time: best effort, no guarantee.

## Scope of particular interest

- Executor, hooks and capability broker: bypassing admission limits, or
  escalating a shadow/opt-in capability to unapproved execution.
- Meta-router and data classes: routing sensitive data to public/free
  providers or unapproved tools/skills.
- Secret handling: any path that writes credentials into the repository,
  logs, reports, CI artifacts or a model context.
- CI/CD of this snapshot: privileged triggers, token permissions, action
  pinning, untrusted cache/artifacts.
- The snapshot itself: a file included by mistake containing personal or
  operational data, or third-party material without a license.

## Notes

- Full-access modes are an explicit choice of the machine owner; their
  existence is not a vulnerability, bypassing their configured controls
  is.
- Secret scanners reduce risk, they do not eliminate it. A report about
  a residual in this snapshot is welcome and handled as an incident:
  rotation first, then removal, then post-mortem.
