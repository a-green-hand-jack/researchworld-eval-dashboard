"""C2 summary from results/size/<cell>.parquet: paired log-volume ratio to split-L2 under three measures (per replicate mean over points; CI across replicates),
overall and by tercile of the predicted minimum component (distance to the boundary); ranking flips vs the margin 0.1; excess mass over the oracle HPD of equal volume.
usage: python code/analysis/c2_summary.py [cell ...] -> results/summary_size.csv, results/summary_size_strata.csv
       python code/analysis/c2_summary.py --real [name ...] -> results/summary_size_real.csv, results/summary_size_real_strata.csv (from results/size_real/<name>.parquet; R splits x items, strata = terciles of min yhat)"""
import sys, glob, os
import numpy as np, pandas as pd
from scipy.stats import t as tdist
MEAS = ("leb", "fr", "ait"); MARGIN = 0.1; ESS_MIN = 100.0   # a paired log-ratio is kept only if the importance-sampling effective sample size of both regions is >= ESS_MIN
def ci(x):
    x = np.asarray(x, float); n = len(x); m = x.mean(); se = x.std(ddof=1) / np.sqrt(n); h = tdist.ppf(0.975, n - 1) * se; return m, se, m - h, m + h
def load(f, tag=None):
    d = pd.read_parquet(f)
    for m in MEAS: d["lv_" + m] = np.log(np.clip(d["vol_" + m], 1e-300, None))
    base = d[d.method == "split-L2"].set_index(["rep", "pt"] if "pt" in d else ["rep", "item"])
    key = list(zip(d.rep, d.pt if "pt" in d else d.item))
    for m in MEAS:
        d["dlv_" + m + "_raw"] = d["lv_" + m].values - base.loc[key, "lv_" + m].values
        ok = (d["ess_" + m].values >= ESS_MIN) & (base.loc[key, "ess_" + m].values >= ESS_MIN)
        d["ok_" + m] = ok; d["dlv_" + m] = np.where(ok, d["dlv_" + m + "_raw"], np.nan)
    return d
def summarize(d, cell, by=None):
    rows = []
    d = d.copy(); d["stratum"] = by(d) if by else "all"
    for (st, me), g in d.groupby(["stratum", "method"]):
        r = dict(cell=cell, stratum=st, method=me)
        for m in MEAS:
            per = g.groupby("rep")["dlv_" + m].mean().dropna(); mu, se, lo, hi = ci(per); r.update({f"dlv_{m}": mu, f"dlv_{m}_lo": lo, f"dlv_{m}_hi": hi, f"frac_kept_{m}": float(g["ok_" + m].mean())})
            r[f"ess_{m}_median"] = g["ess_" + m].median()
            if "excess_" + m in g: r[f"excess_{m}"] = g.groupby("rep")["excess_" + m].mean().mean()
        # flip: sign of dlv differs between leb and ait with both beyond the margin or one beyond margin opposite sign
        r["flip_leb_vs_ait"] = bool((r["dlv_leb_lo"] > MARGIN and r["dlv_ait_hi"] < -MARGIN) or (r["dlv_leb_hi"] < -MARGIN and r["dlv_ait_lo"] > MARGIN))
        r["spread_leb_ait"] = r["dlv_leb"] - r["dlv_ait"]
        rows.append(r)
    return rows
if __name__ == "__main__":
    if sys.argv[1:2] == ["--real"]:
        names = sys.argv[2:] or sorted(os.path.basename(f)[:-8] for f in glob.glob("results/size_real/*.parquet")); A, Bs = [], []
        for c in names:
            d = load(f"results/size_real/{c}.parquet"); A += summarize(d, c)
            Bs += summarize(d, c, lambda x: pd.qcut(x["min_yhat"], 3, labels=["near-boundary", "mid", "interior"]).astype(str))
        pd.DataFrame(A).to_csv("results/summary_size_real.csv", index=False); pd.DataFrame(Bs).to_csv("results/summary_size_real_strata.csv", index=False); sys.exit(0)
    import re   # the D=3 / D=10 kappa-family size runs (P3 test, code/analysis/p3_spread.py) are analysed there, not in the 19-cell C2 grid
    cells = sys.argv[1:] or sorted(c for c in (os.path.basename(f)[:-8] for f in glob.glob("results/size/*.parquet")) if not re.match(r"D(3|10)_n500_k", c))
    A, Bs = [], []
    for c in cells:
        d = load(f"results/size/{c}.parquet"); A += summarize(d, c)
        terc = lambda x: pd.qcut(x["min_yhat"], 3, labels=["near-boundary", "mid", "interior"]).astype(str)
        Bs += summarize(d, c, terc)
    pd.DataFrame(A).to_csv("results/summary_size.csv", index=False); pd.DataFrame(Bs).to_csv("results/summary_size_strata.csv", index=False)
