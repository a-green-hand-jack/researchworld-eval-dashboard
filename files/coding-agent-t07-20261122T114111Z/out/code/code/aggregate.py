"""Aggregate raw grid output with assertions -> split-level table and bootstrap summaries.
Usage: python -I aggregate.py <resdir>"""
import sys, os, glob, json
import numpy as np, pandas as pd
resdir = sys.argv[1]
cfg = json.load(open(resdir + "/config.json"))
OPENLLM = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
B = 2000
REF = "random-mean"

files = sorted(glob.glob(resdir + "/raw/*.csv.gz"))
exp = [(b, s, sp) for b in cfg["benches"] for s in cfg["schemes"] for sp in range(cfg["nsplits"]) if not (s == "org" and b not in OPENLLM)]
assert len(files) == len(exp), (len(files), len(exp))
df = pd.concat([pd.read_csv(f, keep_default_na=False) for f in files], ignore_index=True)
assert df.rev.nunique() == 1 and df.rev.iloc[0] == cfg["rev"], ("code revision mismatch", df.rev.unique(), cfg["rev"])
for c in ["mae", "rmse", "bias", "rho", "tau"]:
    assert df[c].notna().all(), c
assert df.mae.between(0, 1).all() and df.rmse.between(0, 1).all() and df.rho.between(-1, 1).all() and df.tau.between(-1, 1).all()
assert set(zip(df.bench, df.scheme, df.split)) == set(exp)
methods = sorted(df.method.unique())
print("methods:", methods)
# completeness: every (bench,scheme,split) has the same method set; replicate counts
cnt = df.groupby(["bench", "scheme", "split", "n", "method"]).rep.nunique()
det = df.method.str.startswith(("anchor", "info"))
assert (cnt[cnt.index.get_level_values("method").map(lambda m: m.startswith(("anchor", "info")))] == 1).all()
assert (cnt[~cnt.index.get_level_values("method").map(lambda m: m.startswith(("anchor", "info")))] == cfg["nreps"]).all()
nm = df.groupby(["bench", "scheme", "split", "n"]).method.nunique()
assert nm.nunique() == 1, nm.value_counts()
print("degenerate (constant prediction) rate by method:\n", df.groupby("method").degen.mean().round(4).to_string())

sp = (df.groupby(["bench", "scheme", "split", "n", "method"])
        .agg(mae=("mae", "mean"), rmse=("rmse", "mean"), bias=("bias", "mean"), rho=("rho", "mean"), tau=("tau", "mean"),
             degen=("degen", "mean"), T=("T", "first"), M_src=("M_src", "first"), N=("N", "first"),
             shift=("shift", "first"), nrep=("rep", "nunique")).reset_index())
sp.to_csv(resdir + "/split_level.csv", index=False)
print("split-level rows:", len(sp))

rng = np.random.default_rng(2024)
rows = []
for (scheme, n), g in sp.groupby(["scheme", "n"]):
    benches = sorted(g.bench.unique())
    nsp = cfg["nsplits"]
    piv = {}
    for m in methods:
        gm = g[g.method == m]
        arr = np.full((len(benches), nsp), np.nan)
        for i, b in enumerate(benches):
            x = gm[gm.bench == b].sort_values("split")
            if len(x): arr[i, x.split.values] = x[["mae", "rho", "tau", "bias", "rmse"]].values[:, 0]
        piv[m] = {k: np.full((len(benches), nsp), np.nan) for k in ["mae", "rho", "tau", "bias", "rmse"]}
        for i, b in enumerate(benches):
            x = gm[gm.bench == b].sort_values("split")
            for k in piv[m]:
                if len(x): piv[m][k][i, x.split.values] = x[k].values
    if any(np.isnan(piv[m]["mae"]).any() for m in methods if (g.method == m).any() and m == REF):
        raise AssertionError("missing splits")
    bi = rng.integers(0, len(benches), (B, len(benches)))
    si = rng.integers(0, nsp, (B, len(benches), nsp))
    def boot(f):  # f: [bench, split] array -> B bootstrap means (two-level resampling)
        return np.array([f[bi[k][:, None], si[k]].mean() for k in range(B)])
    ref = piv[REF]
    for m in methods:
        if np.isnan(piv[m]["mae"]).any():   # method not defined at this n (e.g. none) -> skip
            continue
        lr = np.log(piv[m]["mae"] / ref["mae"])
        r = dict(scheme=scheme, n=n, method=m, nbench=len(benches), nsplit=nsp,
                 mae=piv[m]["mae"].mean() * 100, bias=piv[m]["bias"].mean() * 100, rho=piv[m]["rho"].mean(), tau=piv[m]["tau"].mean())
        lrr = np.log(piv[m]["rmse"] / ref["rmse"])
        # benchmark-only bootstrap (resample benchmarks; per-benchmark mean over splits) as a sensitivity check on the two-level interval
        bm = lr.mean(1)
        bsb = np.array([bm[rng.integers(0, len(benches), len(benches))].mean() for _ in range(B)])
        r["logratio_blo"], r["logratio_bhi"] = np.percentile(bsb, [2.5, 97.5])
        for name, f in [("logratio", lr), ("lrmse", lrr), ("drho", piv[m]["rho"] - ref["rho"]), ("dtau", piv[m]["tau"] - ref["tau"]),
                        ("absbias", np.abs(piv[m]["bias"]) * 100)]:
            bs = boot(f)
            r[name] = f.mean(); r[name + "_lo"], r[name + "_hi"] = np.percentile(bs, [2.5, 97.5])
        r["winrate"] = (piv[m]["mae"] < ref["mae"]).mean()
        r["ratio"] = np.exp(r["logratio"]); r["ratio_rmse"] = np.exp(r["lrmse"])
        rows.append(r)
S = pd.DataFrame(rows)
assert S.groupby(["scheme", "n"]).method.nunique().nunique() == 1
S.to_csv(resdir + "/summary.csv", index=False)
print(S[(S.n == 50)][["scheme", "method", "mae", "ratio", "logratio_lo", "logratio_hi", "drho", "bias"]].round(3).to_string())
