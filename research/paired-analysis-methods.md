# Paired scenario analysis

This module adds case-level, **paired** policy comparisons rather than comparing unrelated simulation draws. It reports Wilson 95% score intervals for binary outcomes and normal-approximation intervals for paired differences. The intervals are conditional on the arbitrary synthetic scenario generator and must **not** be described as operational confidence intervals or real-world failure probabilities. For paired differences, the approximation is weak for small samples or highly skewed differences.

Reproduce:
```sh
python3 -m unittest tests.test_paired_analysis -v
python3 -m research.paired_analysis --output results/research/paired-comparisons.csv
```

The paired unit is the case, not a one-second interval. This avoids pseudoreplication when the same scenario produces multiple consecutive over-capacity intervals. The next research phase needs independently generated queue/traffic traces and an operational evidence acquisition mechanism.
