"""H5: closed forms vs measured error on synthetic data (E7 synth), and the theory checks (E7 theory) summary.
usage: python3 experiments/analyze_e7.py <out_dir>"""
import sys, glob, os, json
import numpy as np, pandas as pd

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
D = pd.concat([pd.read_csv(f).assign(src=os.path.basename(f)) for f in sorted(glob.glob("/hutian/results/e7_synth_[0-9].csv") + glob.glob("/hutian/results/e7_synthcv_[0-9].csv"))], ignore_index=True)
print("synthetic reps", D.rep.nunique(), "rows", len(D))
cell = ["spectrum", "rho1", "M", "fit", "k"]
# mean over replications within a (cell,k) of the squared-RMSE quantities, then RMSE: the prediction targets the expected MSE
G = D.groupby(cell).agg(measured=("measured", lambda x: np.sqrt((x ** 2).mean())), bayes_true=("bayes_true", lambda x: np.sqrt((x ** 2).mean())),
                        bayes_sel=("bayes_sel", lambda x: np.sqrt((x ** 2).mean())), effective=("effective", lambda x: np.sqrt((x ** 2).mean())),
                        lower_bound=("lower_bound", lambda x: np.sqrt((x ** 2).mean())), r_hat=("r_hat", "mean"), r_eff=("r_eff", "mean"), r_true=("r_true", "mean"),
                        n=("rep", "nunique")).reset_index()
for p in ["bayes_true", "bayes_sel", "effective"]:
    G["gap_" + p] = np.abs(G[p] - G.measured) / G.measured
# prediction inside the 95% bootstrap CI (over replications) of the measured MSE, per cell
def ci_hit(g, col):
    m = (g.measured ** 2).values; rng = np.random.default_rng(0)
    bs = np.sqrt(np.array([m[rng.integers(0, len(m), len(m))].mean() for _ in range(1000)]))
    return float(np.percentile(bs, 2.5) <= np.sqrt((g[col] ** 2).mean()) <= np.percentile(bs, 97.5))
hit = D.groupby(cell).apply(lambda g: pd.Series(dict(ci_effective=ci_hit(g, "effective"), ci_bayes_true=ci_hit(g, "bayes_true")))).reset_index()
G = G.merge(hit, on=cell)
G["below_floor"] = G.measured < G.lower_bound * 0.999
G.to_csv(f"{out}/e7_synth_cells.csv", index=False)
rows = []
for fit, g in G.groupby("fit"):
    for p in ["bayes_true", "bayes_sel", "effective"]:
        rows.append(dict(fit=fit, predictor=p, share_within_10pct=(g["gap_" + p] <= 0.10).mean(), median_gap=g["gap_" + p].median(), p90_gap=g["gap_" + p].quantile(0.9), n_cells=len(g),
                         share_M500=(g[g.M == 500]["gap_" + p] <= 0.10).mean(), share_below_floor=g.below_floor.mean(), share_in_CI_M500=g[g.M == 500]["ci_" + p].mean() if "ci_" + p in g else np.nan))
S = pd.DataFrame(rows); S.to_csv(f"{out}/e7_h5_summary.csv", index=False)
pd.set_option("display.width", 200)
print(S.round(3).to_string(index=False))
print("\nshare of (cell,k) within 10% by M and predictor (fit=fa_rtrue)")
g = G[G.fit == "fa_rtrue"]
print(g.groupby("M")[["gap_bayes_true", "gap_bayes_sel", "gap_effective"]].agg(lambda x: (x <= 0.1).mean()).round(3).to_string())
print("by spectrum"); print(g.groupby("spectrum")[["gap_bayes_true", "gap_bayes_sel", "gap_effective"]].agg(lambda x: (x <= 0.1).mean()).round(3).to_string())
print("by rho1"); print(g.groupby("rho1")[["gap_bayes_true", "gap_bayes_sel", "gap_effective"]].agg(lambda x: (x <= 0.1).mean()).round(3).to_string())
print("failing cells (effective gap > 10%), top 20"); print(g.sort_values("gap_effective", ascending=False).head(20)[cell + ["measured", "effective", "bayes_true", "gap_effective"]].round(3).to_string(index=False))
th = "/hutian/results/e7_theory/theory_summary.json"
if os.path.exists(th): print(open(th).read()[:3000])
