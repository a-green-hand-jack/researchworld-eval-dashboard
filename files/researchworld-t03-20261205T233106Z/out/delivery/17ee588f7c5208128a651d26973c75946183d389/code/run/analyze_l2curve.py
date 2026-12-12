"""Explanation-level threshold curve (experiment-repo#6, item 2): adequate fraction when a run counts as adequate if its relative L2
error against phi* is <= tol, tol in {0.10, 0.20, 0.30}; instance adequate if >= 90 % of its 20 runs are (no sign condition, as the 'l2' variant of
cellstats.VARIANTS); protocol F, both explainers, all budgets of the stochastic cells (d > 11) and the library default of the other cells.
usage: analyze_l2curve.py [OUT_DIR] [RESULT_DIR]   -> l2_threshold_curve.csv  (verdicts from the stratified-bootstrap CI as everywhere)"""
import sys, os, glob; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
import analysis as A, cellstats as C

out = sys.argv[1] if len(sys.argv) > 1 else A.OUT
resdir = sys.argv[2] if len(sys.argv) > 2 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
TOLS = (0.10, 0.20, 0.30)
cs = pd.read_csv(os.path.join(resdir, "cell_summary.csv"))
cells = cs[cs.protocol == "F"][["dataset", "model", "explainer"]].drop_duplicates().itertuples(index=False)
rows = []
for dn, mn, ex in cells:
    rec = A.load_setup(dn, mn, out); R = A.load_runs(dn, mn, ex, "F", out)
    inst = R["inst"]; ref = rec["phiF"][inst]; strat = rec["stratum"][inst]
    ok = np.isfinite(ref).all(1)
    res = A.run_metrics(R["phi"][ok], ref[ok]); strat = strat[ok]; grid = R["grid"]
    d = R["phi"].shape[-1]; stoch = d > 11
    for bi, m in enumerate(grid):
        if not stoch and bi != len(grid) - 1: continue
        for tol in TOLS:
            p = (res["rel_l2"][:, bi] <= tol).mean(-1)
            f, lo, hi, v = C.frac_ci(p >= 0.90 - 1e-9, strat, seed=bi)
            rows.append(dict(dataset=dn, model=mn, explainer=ex, m=int(m), rows_B=float(R["rows"][ok][:, bi].mean()), is_default=int(bi == len(grid) - 1),
                             default_stochastic=int(stoch), d=d, tol_rel_l2=tol, frac_adequate=f, ci_lo=lo, ci_hi=hi, verdict=v,
                             n_inst=int(ok.sum()), median_rel_l2=float(np.median(res["rel_l2"][:, bi]))))
df = pd.DataFrame(rows)
df.to_csv(os.path.join(resdir, "l2_threshold_curve.csv"), index=False)
t = df[(df.is_default == 1) & (df.default_stochastic == 1)].pivot_table(index=["dataset", "model", "explainer"], columns="tol_rel_l2", values="frac_adequate")
print(t.round(3).to_string())
