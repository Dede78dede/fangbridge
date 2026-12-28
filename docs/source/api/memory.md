# Memory v7 API

## Overview

The cognitive memory system uses a two-trace architecture with exponential decay.

```{eval-rst}
.. automodule:: fangbridge.core.memory
   :members:
   :undoc-members:
```

## Mathematical Foundation

### Ebbinghaus Forgetting Curve

The memory decay follows the Ebbinghaus exponential forgetting curve:

$$w(t) = e^{-t/\tau}$$

Where:
- $t$ is time since last access (hours)
- $\tau = 24$ hours (memory half-life ≈ 16.6 hours)

### Reciprocal Rank Fusion (RRF)

Two memory traces (hippocampal and neocortical) are fused using RRF:

$$\text{RRF}(d) = \sum_{r \in R} \frac{1}{k + r(d)}$$

Where $k = 60$ is a smoothing constant.

### Cosine Similarity

Memory deduplication uses cosine similarity:

$$\text{cos}(\theta) = \frac{u \cdot v}{||u|| \cdot ||v||}$$

Implemented with IEEE 754 compliant `math.isclose` and Kahan summation for numerical stability.
