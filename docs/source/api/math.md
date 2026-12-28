# Math Utilities API

```{eval-rst}
.. automodule:: fangbridge.utils.math_utils
   :members:
   :undoc-members:
```

## Numerical Stability

All floating-point operations use:
- `math.isclose` with `rel_tol=1e-9`
- Kahan summation for dot products
- Condition number checks for near-orthogonal vectors
- Clamped exponents to prevent underflow
