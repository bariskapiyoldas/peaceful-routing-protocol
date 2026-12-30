# Evidence-aware network recovery — reproducibility artifacts

Barış Kapıyoldaş, Independent Researcher, Türkiye. 30 December 2026.

These files accompany the research letter *When Is Old-Path Capacity Safe to Reuse? Evidence-Aware Admission During Network Recovery*. This repository directory contains **only code and synthetic experimental data**, not the new manuscript. The data describe a causal discrete-time simulation, not real network traffic or field deployment performance.

## Files and reproduction

- `recovery_evidence.py`: finite-backlog model, delivered-report consumer and five admission policies.
- `test_recovery_evidence.py`: five unit tests, including 800 additional paired scenario configurations.
- `sensitivity.py`: paired headroom sweep and nominal intervals.
- `plot_results.py`: rebuild the headroom plot locally (requires matplotlib).
- `cases-2027.zip`, `cases-2028.zip`, `cases-2029.zip`: each contains the original per-case CSV in `results/`. Extract them in this directory.
- `results/summary-*.csv`, `results/headroom-2027.csv`: aggregate results and sweep.
- `SHA256SUMS`: checksums of extracted original CSV and code files.
- `test-log.txt`: test output from the research package.

Run in this directory with Python 3.12 (model and tests use only the standard library):

```sh
python -m unittest -v
python recovery_evidence.py --seed 2027
python recovery_evidence.py --seed 2028
python recovery_evidence.py --seed 2029
python sensitivity.py
python plot_results.py
```

Eight configurations × three seeds × 1,000 scenarios = 24,000 synthetic scenario configurations; each is evaluated under five policies (120,000 policy evaluations). Workload realizations are paired and reused across configurations; they are not independent real-world incidents. The headroom sweep reuses nominal traces. A blank first-admission value means no admission during the simulated horizon; the restricted wait equals the horizon for censored cases. The `exceed` column counts modeled capacity-exceeding intervals; `bad_bound` counts intervals in which actual residual contribution exceeds the asserted bound.

All generated cases are synthetic. No employer/customer data or device observations are included.
