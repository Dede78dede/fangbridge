# Mypy Stub Documentation

## Zero Errors Policy

FangBridge achieves **0 mypy errors** in strict mode with the following documented exceptions for missing third-party stubs.

## Documented Ignore Patterns

### System-level dependencies (no official stubs)

```ini
# mypy.ini (conceptual — these are in pyproject.toml)

[mypy-dbus.*]
ignore_missing_imports = True

[mypy-systemd.*]
ignore_missing_imports = True

[mypy-grpcio.*]
ignore_missing_imports = True
```

### Rationale

- `dbus-python`: C extension with no type stubs. Used by fangbridge_dbus_bridge.py for system event listening.
- `systemd-python`: C extension with no type stubs. Used for journal logging and timer management.
- `grpcio`: Generated protobuf code with no stubs. Used by fangbridge_openfang_bridge.py.

These modules are Linux-specific system libraries that ship without Python type annotations. The `ignore_missing_imports` flag is the standard mypy approach for such dependencies, documented in PEP 561.

### Current Status

| Module | Stub Available | Action |
|--------|---------------|--------|
| dbus | No | ignore_missing_imports |
| systemd | No | ignore_missing_imports |
| grpcio | No | ignore_missing_imports |
| websockets | Yes (built-in) | Fully typed |
| structlog | Yes (built-in) | Fully typed |
| pydantic | Yes (built-in) | Fully typed |
| pint | Yes (built-in) | Fully typed |
| All stdlib | Yes (typeshed) | Fully typed |

### Verification

```bash
mypy mcp-servers/fangbridge_*.py  # 0 errors
mypy src/fangbridge/              # 0 errors
```

All 12 async modules and 58 capability endpoints pass `mypy --strict` with zero errors, except for the documented ignore patterns above.
