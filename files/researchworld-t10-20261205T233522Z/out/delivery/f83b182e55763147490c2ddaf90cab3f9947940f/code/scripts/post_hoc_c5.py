"""Post hoc (labeled so): C5 decision accuracy of the E6 diagnostic.  For every E6 cell (predictor x (n, N), constructed pools; the 60 predictors'
cells of the E4 grid) the *measured better arm* is the shorter of the shipped PPI++ interval (ppipp) and the recalibrated pooled-spline interval
(pool_spline: the cross-fitted learned-g interval at the same n, the same column `ratio_pool_spline_vs_fallback` of results/e6_rules.csv; it is NOT
the oracle-g interval), judged by the mean paired width ratio w_pool_spline / w_ppipp over the R repetitions, **among arms with valid coverage**
(Wilson lower bound >= 0.94, results/e4_spectrum.csv rows learner=spline): both valid -> the shorter; only one valid -> that arm; neither -> the cell
is undetermined and counted apart.  The any-coverage variant ignores validity (every cell, shorter mean width), for comparison with the filtered one; the mean width of the recalibrated arm is dominated by blow-up repetitions at n=100 with heavy-tailed predictors.  Cells where the two widths differ by less than 2% (|ratio-1| <= 0.02) are 'toss-up' cells: reported in
the table, excluded from the headline accuracy.  The diagnostic's choice per cell is the rule's majority (share of repetitions that recalibrate > 0.5) and
the per-repetition accuracy is the expected share of repetitions choosing the better arm (share_recalibrate if pool_spline is better, else 1 - share).
Rules S0, S1 (primary), S2 as in DESIGN v3-A.  Also: sd of rho_hat across repetitions against n and rho (results/e6_diag.csv).
Randomness: the repetitions inside each cell (the cell decision is a point estimate; the interval on the cell-level agreement share is Wilson over
cells, which treats the cells as independent although the cells of one predictor share a pool: a coarse lower bound on the uncertainty).
Outputs: results/e6_decision_cells.csv, results/e6_decision_accuracy.csv, results/e6_rho_sd.csv.  Usage: python3 -I scripts/post_hoc_c5.py"""
import sys, os
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from summarize_e3 import wilson

rules = pd.read_csv("results/e6_rules.csv"); rules = rules[rules.fallback == "ppipp"]
sp = pd.read_csv("results/e4_spectrum.csv"); sp = sp[(sp.learner == "spline") & (sp.kind != "control_affine")][["name", "n", "N", "valid", "valid_ppipp", "ratio_measured"]]
d = rules.merge(sp, on=["name", "n", "N"], how="inner", validate="m:1")
assert np.allclose(d.ratio_pool_spline_vs_fallback, d.ratio_measured), "pool_spline ratio of e6_rules != learned-g ratio of e4_spectrum"
d["status"] = np.select([(d.valid == 1) & (d.valid_ppipp == 1), (d.valid == 1), (d.valid_ppipp == 1)], ["both valid", "only pool_spline valid", "only ppipp valid"], "neither valid")
d["better"] = np.where(d.status == "neither valid", "undetermined", np.where(d.status == "only pool_spline valid", "pool_spline", np.where(d.status == "only ppipp valid", "ppipp",
                       np.where(d.ratio_pool_spline_vs_fallback < 1, "pool_spline", "ppipp"))))
d["better_any"] = np.where(d.ratio_pool_spline_vs_fallback < 1, "pool_spline", "ppipp")  # shorter mean width, coverage ignored
d["toss_up"] = ((d.ratio_pool_spline_vs_fallback - 1).abs() <= 0.02).astype(int)
d["choice"] = np.where(d.share_recalibrate > 0.5, "pool_spline", "ppipp")
d["rep_accuracy"] = np.where(d.better == "pool_spline", d.share_recalibrate, 1 - d.share_recalibrate)
d["match"] = (d.choice == d.better).astype(int)
d["match_any"] = (d.choice == d.better_any).astype(int)
d["rep_accuracy_any"] = np.where(d.better_any == "pool_spline", d.share_recalibrate, 1 - d.share_recalibrate)
d.loc[d.better == "undetermined", ["match", "rep_accuracy"]] = np.nan  # (the any-coverage columns keep every cell)
d.drop(columns=["ratio_measured"]).to_csv("results/e6_decision_cells.csv", index=False)
out = []
for rule, g in d.groupby("rule"):
    for nn, gn in list(g.groupby("n")) + [("all", g)]:
        for tag, h in (("all determined cells", gn[gn.better != "undetermined"]), ("excluding toss-ups (|ratio-1|<=2%)", gn[(gn.better != "undetermined") & (gn.toss_up == 0)]),
                       ("both arms valid", gn[gn.status == "both valid"]), ("any coverage (every cell; shorter mean width, validity ignored)", gn)):
            if len(h) == 0: continue
            anyc = tag.startswith("any")
            if anyc: h = h.assign(match=h.match_any, rep_accuracy=h.rep_accuracy_any, better=h.better_any)
            k = int(h.match.sum()); lo, hi = wilson(k, len(h))
            out.append(dict(rule=rule, n=nn, cells=tag, n_cells=len(h), n_match=k, agreement=k / len(h), agree_lo=lo, agree_hi=hi,
                            mean_rep_accuracy=h.rep_accuracy.mean(), n_pool_spline_better=int((h.better == "pool_spline").sum()),
                            baseline_always_ppipp=1 - (h.better == "pool_spline").mean(), baseline_always_recalibrate=(h.better == "pool_spline").mean(),
                            n_undetermined_in_n=int((gn.better == "undetermined").sum()), n_cells_in_n=len(gn)))
a = pd.DataFrame(out); a.to_csv("results/e6_decision_accuracy.csv", index=False)
pd.set_option("display.width", 220); print(a[a.rule == "S1"].round(3).to_string())
print(a[(a.cells == "all determined cells") & (a.n == "all")].round(3).to_string())
x = pd.read_csv("results/e6_diag.csv"); x["rho_bin"] = pd.cut(x.rho_pool, [-1, 0.0, 0.03, 0.1, 1], labels=["<=0", "(0,.03]", "(.03,.1]", ">.1"])
t = x.groupby(["n", "rho_bin"], observed=True).agg(cells=("rho_hat_sd", "size"), median_sd_rho_hat=("rho_hat_sd", "median"), median_bias=("rho_hat_mean", lambda s: np.nan),
                                                  median_se_reported=("se_mean", "median")).reset_index()
t["median_bias"] = [ (x[(x.n == r.n) & (x.rho_bin == r.rho_bin)].rho_hat_mean - x[(x.n == r.n) & (x.rho_bin == r.rho_bin)].rho_pool).median() for r in t.itertuples()]
t["median_threshold_1.645se"] = [1.645 * x[(x.n == r.n) & (x.rho_bin == r.rho_bin)].se_mean.median() for r in t.itertuples()]
t.to_csv("results/e6_rho_sd.csv", index=False); print(t.round(4).to_string())
x["log_sd"] = np.log(x.rho_hat_sd); x["log_n"] = np.log(x.n)
m = np.polyfit(x.log_n, x.log_sd, 1); print("log sd(rho_hat) ~ log n slope", m[0])
