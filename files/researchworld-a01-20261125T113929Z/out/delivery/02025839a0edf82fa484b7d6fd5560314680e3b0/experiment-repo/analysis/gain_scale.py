"""Observed fine-tune gain scale (OLL): per task and per task family. 'median' = median over pairs with a positive gain (conditional on improving),
'p95' = 95th percentile over all pairs (used for ceiling (c) and feasibility)."""
import numpy as np, pandas as pd
from common import *
from src import plausibility as P


def gain_table():
    b = board("oll"); ar = arena("oll")
    pairs = P.gain_pairs(b); G = P.gains(b, pairs)
    rows = []
    for j, tname in enumerate(b.tasks):
        g = G[:, j]; pos = g[g > 0]
        rows.append(dict(level="task", name=tname, family=b.family[j], n_pairs=len(g), share_positive=float((g > 0).mean()),
                         gain_median=float(np.median(pos)) if len(pos) else np.nan, gain_p95=float(max(np.quantile(g, 0.95), 0)),
                         sigma_score=float(ar.sigma[j])))
    T = pd.DataFrame(rows)
    T["gain_median_cost_units"] = T.gain_median / T.sigma_score; T["gain_p95_cost_units"] = T.gain_p95 / T.sigma_score
    fam = T.groupby("family").agg(n_tasks=("name", "size"), n_pairs=("n_pairs", "first"), share_positive=("share_positive", "median"),
                                  gain_median=("gain_median", "median"), gain_p95=("gain_p95", "median"),
                                  gain_median_cost_units=("gain_median_cost_units", "median"),
                                  gain_p95_cost_units=("gain_p95_cost_units", "median")).reset_index()
    fam.insert(0, "level", "family"); fam = fam.rename(columns={"family": "name"}); fam["family"] = fam["name"]
    avg = G.mean(1)
    allr = pd.DataFrame([dict(level="all", name="mean over tasks of per-pair gain", family="all", n_pairs=len(avg),
                              share_positive=float((avg > 0).mean()), gain_median=float(np.median(avg[avg > 0])),
                              gain_p95=float(np.quantile(avg, 0.95)), gain_median_cost_units=np.nan, gain_p95_cost_units=np.nan)])
    return pd.concat([T, fam, allr], ignore_index=True), G


if __name__ == "__main__":
    T, G = gain_table()
    T.to_csv(f"{ROOT}/results/release/gain_scale.csv", index=False)
    print(T[T.level != "task"].round(4).to_string())
    print("task-gain correlation (median off-diagonal):", np.median(np.corrcoef(G.T)[np.triu_indices(G.shape[1], 1)]).round(3))
