"""z x g interaction (grid e14): y gains lam * z * g1.  Writes results/summary/lambda_table.csv: bias, RMSE (normalised by beta + gamma = 2)
per estimator, with the predicted REG-L bias (2p - 1) lam (exact projection under Bernoulli p, from the grid's own theory columns for REG-L)."""
import numpy as np
import pandas as pd

a = pd.read_parquet("results/raw/e14.parquet")
rows = []
for (gk, tag, lam, p), g in a.groupby(["graph.kind", "tag", "out.lam", "design.p"]):
    for e in ["DM", "REG-L", "REG-Q", "REG-G", "REG-O"]:
        err = (g[e] - g["tau"]).to_numpy(); n = len(err)
        sd = err.std(ddof=1)
        r = dict(graph=gk, mechanism=tag, lam=lam, p=p, est=e, bias=float(err.mean()), bias_se=float(sd / np.sqrt(n)),
                 rmse_norm=float(np.sqrt((err ** 2).mean()) / 2), n_rep=n)
        r["bias_formula"] = (2 * p - 1) * lam if e in ("REG-L", "REG-O") else np.nan
        if e + "_biaspred" in g:
            r["bias_projection"] = float(g[e + "_biaspred"].mean())
        rows.append(r)
t = pd.DataFrame(rows)
t.to_csv("results/summary/lambda_table.csv", index=False)
print(t[t.est.isin(["REG-L", "REG-Q"])].pivot_table(index=["graph", "mechanism", "lam", "p"], columns="est", values=["bias", "bias_formula", "bias_projection"]).round(3).to_string())
