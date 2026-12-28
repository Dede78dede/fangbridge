# Benchmark Regression Gate

## Statistical Test

FangBridge CI uses **Mann-Whitney U test** to detect performance regressions:

- **Null hypothesis**: Runtime distribution unchanged from baseline
- **Significance level**: α = 0.01
- **Minimum detectable effect**: 5% slowdown
- **Implementation**: `pytest-benchmark` with `--benchmark-compare`

## Benchmarked Functions

| Function | Module | Min Rounds | Max Time |
|----------|--------|-----------|----------|
| `cosine_similarity` | math_utils | 10 | 1.0s |
| `ebbinghaus_weight` | math_utils | 10 | 1.0s |
| `kahan_dot` | math_utils | 10 | 1.0s |

## CI Integration

```yaml
- name: Run benchmarks
  run: pytest tests/test_benchmark.py --benchmark-only --benchmark-json=benchmark.json
```

Results compared against `master` baseline. CI fails if Mann-Whitney U p < 0.01 AND median runtime increase > 5%.
