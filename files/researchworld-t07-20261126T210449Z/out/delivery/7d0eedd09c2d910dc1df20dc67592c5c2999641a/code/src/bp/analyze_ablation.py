"""K7 ablation grid: design x covariate x strata count x budget, same draws and same covariate within a row group.

Methods are named design:covariate[:K divisor] (K = n // divisor strata; default divisor 5). Designs: pre (proportional-allocation
stratified design), post (post-stratification of a random sample), preiso / postiso (+ isotonic smoothing across strata),
reg (regression estimator on the covariate features), rand_mean. Output per (regime group, n, method): MAE, ratio to the random mean,
paired differences to the random mean, to the regression estimator on the same covariate and (for isotonic rows) to the same row
without smoothing; bias^2 and variance over draws. CI: organisation bootstrap, one resample for all benchmarks, B=2000.

usage: python -m bp.analyze_ablation CELLS_DIR OUT_CSV [nd]   (CELLS_DIR from `bp.cells RAW CELLS abl_`)
"""
import sys
import numpy as np
import pandas as pd
from .boot import FamBoot
from .analyze_primary import load

COV = {"s": "all-source solve rate", "sd": "organisation-deduplicated solve rate", "sf": "frontier solve rate (strongest 20% of sources)",
       "sf10": "frontier solve rate (strongest 10%)", "sf40": "frontier solve rate (strongest 40%)"}
DESIGN = {"pre": "stratified design", "preiso": "stratified design + isotonic", "post": "post-stratified", "postiso": "post-stratified + isotonic",
          "ney": "stratified, Neyman-type allocation (fitted on sources)", "neyiso": "stratified, Neyman-type allocation + isotonic", "reg": "regression estimator", "rand_mean": "random sample mean"}


def parse(m):
    p = m.split(":")
    if m == "rand_mean":
        return m, "none", None
    div = int(p[2]) if len(p) > 2 else 5
    return p[0], p[1], div


def main(cells_dir, out, nd=False):
    c = load(cells_dir)
    if nd:  # non-degenerate test models only (true accuracy in [5%, 95%])
        c = c[(c.truth >= .05) & (c.truth <= .95)]
    fb = FamBoot(c.family.unique(), B=2000, seed=1)
    c = c.assign(bias2_pts=c.bias_pts ** 2)
    rows = []
    for gname, mask in (("R1 top-10%", c.fold == "r1_10"), ("R0 random", c.regime == "r0")):
        for n in sorted(c.n.unique()):
            sub = c[mask & (c.n == n)]
            if sub.empty:
                continue
            pv = sub.pivot_table(index=["bench", "fold", "model", "family"], columns="method", values="mae_pts").reset_index()
            b2 = sub.pivot_table(index=["bench", "fold", "model", "family"], columns="method", values="bias2_pts").reset_index()
            vr = sub.pivot_table(index=["bench", "fold", "model", "family"], columns="method", values="var_pts").reset_index()
            ref = fb.wmean_by_bench(pv, "rand_mean").mean(1)
            for m in [x for x in pv.columns if x not in ("bench", "fold", "model", "family")]:
                des, cov, div = parse(m)
                st = fb.wmean_by_bench(pv, m).mean(1)
                row = dict(regime=gname, n=n, method=m, design=DESIGN[des], covariate=COV.get(cov, cov), strata=("n/%d" % div) if div else "",
                           n_test_models=len(pv), n_benchmarks=pv.bench.nunique(), mae=st[0], mae_lo=np.percentile(st[1:], 2.5), mae_hi=np.percentile(st[1:], 97.5),
                           ratio_to_random=st[0] / ref[0], ratio_lo=np.percentile(st[1:] / ref[1:], 2.5), ratio_hi=np.percentile(st[1:] / ref[1:], 97.5))
                for tag, tab in (("bias2", b2), ("var", vr)):
                    row[tag] = fb.wmean_by_bench(tab, m).mean(1)[0]
                # paired difference to the comparison rows
                cmp = {"diff_vs_regression_same_cov": f"reg:{cov}" if des != "reg" and f"reg:{cov}" in pv else None,
                       "diff_vs_proportional_allocation": f"pre:{cov}" if des == "ney" and f"pre:{cov}" in pv else None,
                       "diff_vs_unsmoothed": m.replace("iso", "", 1) if "iso" in des and m.replace("iso", "", 1) in pv else None}
                for k, o in cmp.items():
                    if o is None or o == m:
                        row[k] = row[k + "_lo"] = row[k + "_hi"] = np.nan
                        continue
                    q = pv.assign(d=pv[m] - pv[o])
                    s = fb.wmean_by_bench(q, "d").mean(1)
                    row[k], row[k + "_lo"], row[k + "_hi"] = s[0], np.percentile(s[1:], 2.5), np.percentile(s[1:], 97.5)
                rows.append(row)
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main(*sys.argv[1:3], nd=len(sys.argv) > 3 and sys.argv[3] == "nd")
