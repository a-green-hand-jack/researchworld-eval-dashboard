"""Review item 5 (idea-repo#7): the frontier table, exact-HT against regression with a bias-aware interval, as a function of the degree.
python3 scripts/analyze_r4c.py -> results/summary/r4_frontier.csv
  HT-exact / REG-L RMSE vs d and a 95% half-width 1.96 * RMSE for HT (unbiased: the half-width of its interval is 1.96 sd), from e3 (ER, p = .5, median over response cells)
  mean widths of the bias-aware (constant B), oracle-M and iid intervals vs d, from e7 (Bernoulli), in-class cells (linear, convex, concave), median over cells, p in {.25, .5}
The two blocks are on different grids (e3: n, graphs and responses as in F3; e7: n = 2000, four graph families); they are juxtaposed, not paired."""
import numpy as np
import pandas as pd

e3 = pd.read_csv("results/summary/e3.csv")
e3 = e3[(e3["design.kind"] == "bern") & (e3["design.p"] == 0.5) & e3.est.isin(["HT-exact", "REG-L", "DM"])]
a = (e3.groupby(["graph.d", "est"]).rmse.median().unstack().rename(columns=lambda c: "rmse_" + c).reset_index().rename(columns={"graph.d": "d"}))
a["ht_halfwidth_1.96rmse"] = 1.96 * a["rmse_HT-exact"]
w = pd.read_csv("results/summary/c6b_width.csv")
w = w[(w.grid == "e7") & w.cls.eq("inside") & w["design.p"].isin([0.25, 0.5])]
b = w.groupby("graph.d").agg(width_iid=("width_iid", "median"), width_sandwich=("width_sandwich", "median"), width_biasaware=("width_biasaware", "median"),
                             width_oracleM=("width_oracleM", "median"), n_cells=("width_iid", "size")).reset_index().rename(columns={"graph.d": "d"})
t = a.merge(b, on="d", how="outer")
t["ht_over_biasaware_halfwidth"] = t["ht_halfwidth_1.96rmse"] / (t.width_biasaware / 2)
t["ht_over_oracleM_halfwidth"] = t["ht_halfwidth_1.96rmse"] / (t.width_oracleM / 2)
t.to_csv("results/summary/r4_frontier.csv", index=False)
pd.set_option("display.width", 250, "display.max_columns", 30)
print(t.round(3).to_string())

# ---- review item 6: fraction of the spillover recovered by the centre of the bias-aware interval (REG-L), by class and design (e7, e11)
# recovered = (estimate - beta) / (tau - beta) = 1 + bias / (tau - beta); beta = 1 and tau - beta = gamma (= 1) in these grids except heterogeneous ones.
rows = []
cl = pd.read_csv("results/summary/c6c_cells.csv")
for g in ("e7", "e11"):
    raw = pd.read_parquet(f"results/raw/{g}.parquet")
    for c in ("out.kappa", "out.w2", "out.kind", "out.shape"):
        if c not in raw:
            raw[c] = np.nan
    raw["rec_L"] = (raw["REG-L"] - 1.0) / (raw["tau"] - 1.0)
    raw["rec_DM"] = (raw["DM"] - 1.0) / (raw["tau"] - 1.0)
    cols = ["graph.kind", "graph.n", "graph.d", "out.kind", "out.kappa", "out.shape", "out.w2", "out.sigma", "out.sigma_alpha", "out.gamma", "design.kind", "design.p"]
    for c in cols:
        if c not in raw:
            raw[c] = np.nan
    cm = raw.groupby(cols, dropna=False).agg(rec_L=("rec_L", "median"), rec_DM=("rec_DM", "median")).reset_index()
    cm["grid"] = g
    rows.append(cm)
rc = pd.concat(rows)
import sys
sys.path.insert(0, "scripts")
from export_tidy import mechanism  # noqa: E402
rc["mech"] = rc.apply(mechanism, axis=1)
rc["class"] = np.where(rc.mech.isin(["linear", "convex", "concave"]), "in-class", "out-of-class")
out = rc.groupby(["grid", "class", "mech", "design.p"]).agg(n_cells=("rec_L", "size"), recovered_REG_L_median=("rec_L", "median"), recovered_REG_L_q10=("rec_L", lambda x: x.quantile(.1)),
                                                       recovered_REG_L_q90=("rec_L", lambda x: x.quantile(.9)), recovered_DM_median=("rec_DM", "median")).reset_index()
out.to_csv("results/summary/r4_recovered.csv", index=False)
print(out.round(2).to_string())
