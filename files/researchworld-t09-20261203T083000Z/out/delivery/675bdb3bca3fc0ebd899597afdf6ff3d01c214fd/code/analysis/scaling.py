"""H1: how the SD of the GATE estimators scales with n and mean degree (E2).

Per graph family, estimator and outcome baseline (iid noise / smooth noise) fit
    log SD = a + b_n log n + b_d log d_mean
over the (n, degree) grid cells; each cell's SD pools the graph instances and replicates.
Reports the slopes with 95% CIs (OLS, t-based) and tests them against the sqrt(d/n) prediction (b_n=-1/2, b_d=+1/2).
Usage: python code/analysis/scaling.py [results/E2.parquet] -> results/summary/E2_scaling.csv
"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, HERE)
from common import to_long, summarize


def fit(cells):
    y = np.log(cells["sd"].to_numpy())
    X = np.column_stack([np.ones(len(cells)), np.log(cells["n_actual"]), np.log(cells["dmean"])])
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    dof = len(y) - 3
    s2 = res @ res / dof
    cov = s2 * np.linalg.inv(X.T @ X)
    se = np.sqrt(np.diag(cov)); t = stats.t.ppf(0.975, dof)
    out = dict(n_cells=len(y), r2=1 - res @ res / ((y - y.mean()) @ (y - y.mean())))
    for i, nm, h0 in [(1, "n", -0.5), (2, "d", 0.5)]:
        out.update({f"b_{nm}": beta[i], f"b_{nm}_lo": beta[i] - t * se[i], f"b_{nm}_hi": beta[i] + t * se[i],
                    f"b_{nm}_p_vs_sqrt": 2 * stats.t.sf(abs((beta[i] - h0) / se[i]), dof)})
    return out


def main(path):
    df = pd.read_parquet(path)
    L = to_long(df)
    L = L[L["est"].isin(["dm", "reg_frac", "oracle"])]
    cells = summarize(L, ["graph", "s_base", "n_nom", "deg_nom"]) if "n_nom" in L else None
    if cells is None:                                   # nominal n / degree come from the task (g_deg_target, n)
        L = L.assign(n_nom=L["n"].round(-2), deg_nom=L["g_deg_target"])
        cells = summarize(L, ["graph", "s_base", "n_nom", "deg_nom"])
    rows = []
    for (g, b, e), c in cells.groupby(["graph", "s_base", "est"]):
        c = c.dropna(subset=["sd"])
        if len(c) >= 6:
            rows.append(dict(graph=g, base=b, est=e, **fit(c)))
    out = pd.DataFrame(rows)
    os.makedirs(os.path.join(os.path.dirname(path), "summary"), exist_ok=True)
    out.to_csv(os.path.join(os.path.dirname(path), "summary", "E2_scaling.csv"), index=False)
    return out


if __name__ == "__main__":
    print(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "results", "E2.parquet")).round(3).to_string())
