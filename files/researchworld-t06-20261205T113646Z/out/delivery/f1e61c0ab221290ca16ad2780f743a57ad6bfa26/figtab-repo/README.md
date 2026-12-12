# figtab-repo

ResearchWorld role: `figtab-repo` (presentation).

See [DISPLAY_PLAN.md](DISPLAY_PLAN.md) for the evidence map and [EVIDENCE_CHECKS.md](EVIDENCE_CHECKS.md) for validation. `presentation/` holds the full-run adapter, display arithmetic, vector styles and a placed-width text audit. Empirical exports and the source-to-display map live under `displays/` in the delivery root.

Run renderer smoke checks (unit fixtures only; no study outputs):

```sh
MPLBACKEND=Agg python3 -m unittest discover -s tests -v
```

The smoke checks were run with Matplotlib 3.11.2 and PyMuPDF 1.28.2. Use the delivery root's `displays/README.md` for the exact command and the full-run artifact map.