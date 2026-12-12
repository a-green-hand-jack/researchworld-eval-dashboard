# Review 3 of Version 1 (release), paper-repo#5, head 520aa1fcdf1a (document/main built-from 520aa1fc, 26 pages, main text to p.9)

Read from the system-built document; new and changed numbers recomputed from `results/`.

Verified against results:
- Equal cost (Section 5.3): mean differences over the tested budgets (KernelSHAP/Leverage) -0.15/-0.14 Pima, -0.15/-0.17 ACS-Income, -0.06/-0.08 ACS-Employment, -0.08/-0.08 German; pooled maximum single-run lead 0.34 at m <= 100 at d = 16, 20 (German KernelSHAP m = 50); from m = 200 within 0.03 (max 0.025). Fig. 10 shows these values.
- Gap AUC 0.98 on all four datasets (0.982-0.984); few-run AUC at r = 3/5/10: 0.88-0.90 / 0.92-0.93 / 0.96.
- Compute 127,968 CPU-s = 35.55 CPU-h (`results/compute_total.csv`, includes failed/rerun jobs); the earlier 37.3 from the partial per-job log is withdrawn. E0 at d = 16/20: ratio 0.949-1.056 as in `results/validation/README.md`.
- results/README.md now says permutation/MC can exceed m; the root README no longer claims the script map is in REPRODUCE.md (it is in figures/README.md, which REPRODUCE.md points to). Abstract, intro and Discussion claims now match what was computed.

Open, not holding (may):
- Section 5.3: "PermutationSHAP ... -0.01 to +0.01 over the rows whose arms use within 10%": the pooled mean is +0.01, but individual model rows reach -0.03..+0.06. Say "mean +0.01".
- Fig. 10 type is small at placed size; legible.

All must findings of reviews 1 and 2 are resolved. Approved.
