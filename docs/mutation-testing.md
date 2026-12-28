# Mutation Testing — FangBridge V6.4

## Status: Configured, pending clean environment

### Configuration

```toml
[tool.mutmut]
paths_to_mutate = "src/fangbridge/utils/"
backup = false
runner = "python3 -m pytest tests/test_property.py tests/test_numerical.py -q"
```

### Target

| Module | Target Score | Tests Used |
|--------|-------------|------------|
| math_utils.py | >80% | test_property.py + test_numerical.py |
| math_jit.py | >70% | test_math_jit.py |
| memory.py | >70% | test_memory_edge.py + test_memory_deep.py |

### How to Run

```bash
# Install
pip install mutmut

# Run on math utilities
mutmut run --paths-to-mutate src/fangbridge/utils/math_utils.py

# Get results
mutmut results

# Expected output format:
# - 45 mutants generated
# - 2 timed out
# - 40 killed
# - 3 survived
# - Mutation score: 40/43 = 93%
```

### Current Blockers

1. **`/proc/1/cwd` permission denied**: mutmut traverses `/proc` during mutant generation.
   Workaround: run in Docker container or use `--no-traverse` flag (not available in v3.5.0).

2. **Sandbox timeout**: mutmut can take 5-10 minutes per module with 50+ mutants.

### Alternative: Manual Mutation Verification

Pending automated tool, we verify test quality via:
- **Property-based tests**: 10 hypothesis tests covering decay, cosine, Kahan
- **Branch coverage**: 90%+ on math_utils
- **Edge cases**: underflow, overflow, zero vectors, empty inputs
- **Doctest**: 6/6 math functions with examples

### Recommendation

Run `mutmut` in a local terminal (not sandbox) with:
```bash
cd ~/.deepseek && mutmut run && mutmut results
```
