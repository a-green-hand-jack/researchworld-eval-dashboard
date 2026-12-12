"""H2 (extrapolation bias): for nonlinear exposure outcomes, does the regression-GATE bias stay put as n grows
and grow with extrapolation distance? Input: results/E3.parquet (or a shard directory glob).

Unit of analysis = one graph instance (graph_seed): its mean error over the replicates is the conditional bias,
so slopes below are over graph instances (n_graphs per cell), not over replicates, and CIs are t-intervals
on those. Writes results/summary/E3_bias_vs_n.csv, E3_bias_vs_deg.csv, E3_bias_vs_ext.csv, E3_instance_bias.csv.

Usage: python code/analysis/extrapolation.py [results/E3.parquet]"""
import os, sys
import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.realpath(__file__)); sys.path.insert(0, HERE)
from common import to_long

ROOT = os.path.dirname(os.path.dirname(HERE))
SPEC = ["reg_frac", "reg_quad", "reg_cubic", "reg_2hop", "reg_sel", "refex", "ridge", "gbm", "dm", "oracle"]


def inst_table(df):
    """One row per (graph instance, scenario, estimator): conditional bias over replicates."""
    ests = [e for e in SPEC if e in df.columns]
    L = to_long(df, ests)
    L["shape"] = L["o_shape"].astype(str) + np.where(L["o_shape"].eq("pow"), L["o_q"].round(1).astype(str), "")
    keys = ["graph", "graph_seed", "n", "g_deg_target", "shape", "est"]
    if "g_sweep" in L:
        keys.insert(0, "g_sweep")
    g = L.groupby(keys, dropna=False).agg(
        tau=("tau", "mean"), ext_dist=("ext_dist", "mean"), bias=("err", "mean"), sd=("err", "std"),
        nrep=("err", "count"), dmean=("dmean", "mean")).reset_index()
    g["rbias"] = g["bias"] / g["tau"].abs()
    return g


def slope(x, y):
    """OLS slope of y on x with a t interval; NaN if fewer than 4 points or no spread in x."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if len(x) < 4 or np.ptp(x) == 0:
        return dict(slope=np.nan, lo=np.nan, hi=np.nan, p=np.nan, npts=len(x))
    r = stats.linregress(x, y)
    t = stats.t.ppf(0.975, len(x) - 2)
    return dict(slope=r.slope, lo=r.slope - t * r.stderr, hi=r.slope + t * r.stderr, p=r.pvalue, npts=len(x))


def main(path=None):
    path = path or os.path.join(ROOT, "results", "E3.parquet")
    df = pd.read_parquet(path)
    g = inst_table(df)
    out = os.path.join(ROOT, "results", "summary"); os.makedirs(out, exist_ok=True)
    rows = []
    # (a) bias vs log n at fixed degree, per graph family, shape, estimator
    sub = g[(g["g_sweep"] == "n")]
    for (gr, sh, est), d in sub.groupby(["graph", "shape", "est"]):
        r = slope(np.log(d["n"]), d["rbias"]); r.update(graph=gr, shape=sh, est=est, n_min=d["n"].min(), n_max=d["n"].max(),
                                                         mean_rbias=d["rbias"].mean(), mean_ext=d["ext_dist"].mean())
        rows.append(r)
    pd.DataFrame(rows).to_csv(os.path.join(out, "E3_bias_vs_n.csv"), index=False)
    # (a') bias vs log degree at nominal n = 4000 (the degree sweep)
    rows = []
    sub = g[g["g_sweep"] == "deg"]
    for (gr, sh, est), d in sub.groupby(["graph", "shape", "est"]):
        r = slope(np.log(d["g_deg_target"]), d["rbias"]); r.update(graph=gr, shape=sh, est=est, mean_rbias=d["rbias"].mean())
        rows.append(r)
    pd.DataFrame(rows).to_csv(os.path.join(out, "E3_bias_vs_deg.csv"), index=False)
    # (b) |relative bias| vs extrapolation distance over all instances (both sweeps), per graph family, shape, estimator
    rows = []
    for (gr, sh, est), d in g.groupby(["graph", "shape", "est"]):
        r = slope(d["ext_dist"], d["rbias"].abs()); r.update(graph=gr, shape=sh, est=est, ext_min=d["ext_dist"].min(), ext_max=d["ext_dist"].max())
        rows.append(r)
    pd.DataFrame(rows).to_csv(os.path.join(out, "E3_bias_vs_ext.csv"), index=False)
    g.to_csv(os.path.join(out, "E3_instance_bias.csv"), index=False)
    print("wrote", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
