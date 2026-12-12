"""Summary of code/analysis/c5_retest.py: per delta_z, what H1, H2, H3 and H4 say on the 16 cells at n_cal = 500 (replications 0-99).
H1: Holm-rejected tests (KS, mean) among all (cell, variant) tests and among the lambda = 0 tests; H2: slope of A[raw] at m_1/2 per generator (interaction_h2.csv, n_cal = 500);
H3: share of regime-contrasts with a measure reversal for the contrasts that involve lambda = 0 (A[*], A_half[*]) and for the others; H4: for lambda = 0 raw vs normalised and raw vs Mondrian,
number of (regime, slab family) rows where the paired CI of the gap difference excludes 0 on the positive side / the negative side / is equivalent.
usage: python3 code/analysis/c5_retest_summary.py results/c5_retest"""
import sys, os
import numpy as np, pandas as pd

out = sys.argv[1]
rows = []
for fl in (1e-6, 1e-4, 1e-3, 1e-2):
    d = os.path.join(out, f"dz{fl:g}")
    h1 = pd.read_csv(os.path.join(d, "h1_pit_tests.csv"))
    l0 = h1.score_family == "alpha_power_lam0"
    rows.append(dict(zero_floor=fl, item="H1 tests (all / lambda=0)", value=f"{len(h1)} / {int(l0.sum())}"))
    rows.append(dict(zero_floor=fl, item="H1 Holm rejections KS+mean (all / lambda=0)", value=f"{int((h1.ks_p_holm_reject | h1.mean_p_holm_reject).sum())} / {int((h1.ks_p_holm_reject | h1.mean_p_holm_reject)[l0].sum())}"))
    it = pd.read_csv(os.path.join(d, "interaction_h2.csv"))
    it = it[(it.contrast == "A[raw]") & (it.reference_measure == "lam_half") & (it.n_cal == 500)]
    for _, r in it.iterrows():
        rows.append(dict(zero_floor=fl, item=f"H2 slope A[raw] m_1/2 {r.generator}", value=f"{r.slope:.3f} [{r.lo:.3f}, {r.hi:.3f}]", excludes_0=bool(r.excludes_0)))
    rv = pd.read_csv(os.path.join(d, "reversals.csv"))
    rv = rv[rv.n_measures >= 2]
    inv = rv.contrast.str.startswith(("A[", "A_half["))
    for nm, m in (("involve lambda=0", inv), ("do not", ~inv)):
        rows.append(dict(zero_floor=fl, item=f"H3 reversal share, contrasts that {nm}", value=f"{int(rv[m].reversal.sum())} / {int(m.sum())}"))
    h4 = pd.read_csv(os.path.join(d, "h4_gap_contrasts.csv")); h4 = h4[h4.score_family == "alpha_power_lam0"]
    for cn, g in h4.groupby("contrast"):
        pos = int(((g.verdict == "different") & (g["mean"] > 0)).sum()); neg = int(((g.verdict == "different") & (g["mean"] < 0)).sum()); eq = int((g.verdict == "equivalent").sum())
        rows.append(dict(zero_floor=fl, item=f"H4 lambda=0 {cn}: positive / negative / equivalent of {len(g)}", value=f"{pos} / {neg} / {eq}"))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(out, "summary.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_colwidth", 90)
print(R.pivot_table(index="item", columns="zero_floor", values="value", aggfunc="first").to_string())
