"""Aggregate ablation (results/ablate) and shift-sweep (results/shift) runs against the main grid.
Usage: python -I aggregate_extra.py   -> results/ablate_summary.csv, results/shift_summary.csv"""
import glob, numpy as np, pandas as pd
R = "/work/results/"
B = 2000
rng = np.random.default_rng(7)
main = pd.read_csv(R + "main/split_level.csv", keep_default_na=False)
import json
MAIN_REV = json.load(open(R + "main/config.json"))["rev"]

def to_split(df):
    return (df.groupby(["bench", "scheme", "split", "n", "method"] + (["tag"] if "tag" in df else []))
              .agg(mae=("mae", "mean"), rho=("rho", "mean"), bias=("bias", "mean"), shift=("shift", "mean"), nrep=("rep", "nunique")).reset_index())

def summarise(sp, keys, ref="random-mean"):
    """sp: split-level rows with column group `keys` (tuple of cols) ; ratio vs ref within same keys & (bench,split)."""
    out = []
    for kv, g in sp.groupby(keys):
        r = g[g.method == ref].set_index(["bench", "split"])
        for m, gm in g.groupby("method"):
            d = gm.set_index(["bench", "split"]).join(r[["mae", "rho"]].add_suffix("_ref"), how="inner")
            benches = sorted(d.index.get_level_values(0).unique())
            lr = np.log(d.mae / d.mae_ref); dr = d.rho - d.rho_ref
            # two-level bootstrap over benchmarks then splits
            arr_lr = {b: lr[b].values for b in benches}; arr_dr = {b: dr[b].values for b in benches}
            bl, bd = [], []
            for _ in range(B):
                bs = rng.choice(len(benches), len(benches))
                l_, d_ = [], []
                for i in bs:
                    a, c = arr_lr[benches[i]], arr_dr[benches[i]]
                    j = rng.integers(0, len(a), len(a)); l_.append(a[j].mean()); d_.append(c[j].mean())
                bl.append(np.mean(l_)); bd.append(np.mean(d_))
            row = dict(zip(keys, kv if isinstance(kv, tuple) else (kv,)))
            row.update(method=m, nbench=len(benches), nsplit=len(lr), mae=d.mae.mean() * 100, bias=d.bias.mean() * 100,
                       logratio=lr.mean(), ratio=np.exp(lr.mean()), lo=np.exp(np.percentile(bl, 2.5)), hi=np.exp(np.percentile(bl, 97.5)),
                       drho=dr.mean(), drho_lo=np.percentile(bd, 2.5), drho_hi=np.percentile(bd, 97.5))
            out.append(row)
    return pd.DataFrame(out)

# ---- ablation
files = glob.glob(R + "ablate/raw/*.csv.gz")
if files:
    ab = pd.concat([pd.read_csv(f, keep_default_na=False) for f in files])
    assert ab.rev.nunique() == 1 and ab.rev.iloc[0] == MAIN_REV
    abs_ = to_split(ab)
    # n_src ablation: reference method random-mean is independent of sources, so ratios are comparable
    base = main[(main.bench.isin(ab.bench.unique())) & (main.scheme.isin(["rand", "top"])) & (main.split < 10) & (main.n.isin([10, 25, 50, 100]))].copy()
    base["tag"] = "default"
    allsp = pd.concat([abs_, base[abs_.columns]], ignore_index=True)
    exp_files = 8 * 2 * 10 * 10
    print("ablation files:", len(files), "expected", exp_files); assert len(files) == exp_files
    S = summarise(allsp[allsp.method.isin(["random-mean", "strat-mean", "random-irt", "random-ridge", "anchor-wmean", "anchor-mix",
                                           "random-cvdiff", "random-cvreg", "random-cvshrink", "strat-cvshrink"])], ["tag", "scheme", "n"])
    S.to_csv(R + "ablate_summary.csv", index=False)
    print(S[(S.n == 50) & S.method.isin(["random-irt", "random-ridge", "random-cvdiff", "random-cvshrink"])].pivot_table(index=["scheme", "method"], columns="tag", values="ratio").round(3).to_string())

# ---- shift sweep
files = glob.glob(R + "shift/raw/*.csv.gz")
if files:
    sh = pd.concat([pd.read_csv(f, keep_default_na=False) for f in files])
    assert sh.rev.nunique() == 1 and sh.rev.iloc[0] == MAIN_REV
    exp_files = 13 * 3 * 10
    print("shift files:", len(files), "expected", exp_files); assert len(files) == exp_files
    shs = to_split(sh)
    base = main[(main.split < 10) & main.scheme.isin(["rand", "top"])].copy()
    allsp = pd.concat([shs, base[shs.columns.intersection(base.columns)]], ignore_index=True)
    allsp = allsp[allsp.method.isin(["random-mean", "strat-mean", "random-irt", "random-ridge", "anchor-wmean", "anchor-mix",
                                     "random-cvdiff", "random-cvreg", "random-cvshrink", "strat-cvshrink", "strat-cvreg"])]
    S = summarise(allsp, ["scheme", "n"])
    S["gap"] = S.scheme.map(allsp.groupby("scheme")["shift"].mean() * 100)
    S.to_csv(R + "shift_summary.csv", index=False)
    print(S[(S.n == 50)].pivot_table(index="method", columns="scheme", values="ratio").round(3).to_string())
