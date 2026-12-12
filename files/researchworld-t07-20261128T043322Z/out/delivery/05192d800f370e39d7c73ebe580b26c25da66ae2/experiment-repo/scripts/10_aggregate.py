"""Aggregate raw split files into per-cell summaries with family-clustered bootstrap CIs for the ratio to random.
usage: 10_aggregate.py <raw dir> <out csv> [B]
Cell = (bench, regime, n, selection, estimator). RMSE/MAE pooled over all targets of all splits of the regime (and draws).
Ratio = pooled RMSE (MAE) / pooled RMSE (MAE) of the random baseline (srs, mean) in the same cell group.
Bootstrap: resample target-model families (clusters) with replacement; models without a family are their own cluster."""
import sys, os, glob, numpy as np, pandas as pd
raw, outcsv = sys.argv[1], sys.argv[2]
B = int(sys.argv[3]) if len(sys.argv) > 3 else 1000
rng = np.random.default_rng(0)
files = sorted(glob.glob(os.path.join(raw, "*.npz")))
groups = {}  # (bench, regime) -> list of loaded dicts
for f in files:
    z = np.load(f, allow_pickle=False)
    d = {k: z[k] for k in z.files}
    groups.setdefault((str(z["bench"]), str(z["regime"]), "ALL"), []).append(d)
    if str(z["regime"]) != "iid":
        groups.setdefault((str(z["bench"]), str(z["regime"]), str(z["split_id"])), []).append(d)
rows = []
for (bench, regime, param), zs in sorted(groups.items()):
    # clusters
    fam = []
    for z in zs:
        T = len(z["theta"])
        fam += list(z["tgt_family"]) if len(z["tgt_family"]) else [f"{z['split_id']}#{i}" for i in range(T)]
    fam = np.array(fam)
    ucl, cl = np.unique(fam, return_inverse=True)
    C = len(ucl)
    counts = rng.multinomial(len(fam), np.full(C, 1 / C), size=B) if False else None
    # bootstrap cluster weights: resample clusters with replacement
    idx = rng.integers(0, C, size=(B, C))
    W = np.zeros((B, C))
    for b in range(B):
        np.add.at(W[b], idx[b], 1)
    allkeys = sorted(set().union(*[set(map(str, z["keys"])) for z in zs]))
    def cluster_sums(key, field):
        s = np.zeros(C); cnt = np.zeros(C); off = 0
        for z in zs:
            T = len(z["theta"])
            ks = list(map(str, z["keys"]))
            if key in ks:
                v = (z["bias"][ks.index(key)].astype(np.float64) ** 2) if field == "bias2" else z[field][ks.index(key)].astype(np.float64)
                if field in ("cover", "halfwidth") and not z["has_ci"][ks.index(key)]:
                    off_skip = True
                    off += T
                    continue
                np.add.at(s, cl[off:off + T], v)
                np.add.at(cnt, cl[off:off + T], 1)
            off += T
        return s, cnt
    cache = {}
    for key in allkeys:
        cache[key] = {fld: cluster_sums(key, fld) for fld in ("mse", "mae", "bias", "bias2", "cover", "halfwidth")}
    for key in allkeys:
        n, sel, est = key.split("|")
        base_key = f"{n}|srs|mean"
        if base_key not in cache:
            continue
        r = dict(bench=bench, regime=regime, param=param, n=int(n), sel=sel, est=est, n_targets=int(cache[key]["mse"][1].sum()), n_clusters=int((cache[key]["mse"][1] > 0).sum()))
        for fld, nm in (("mse", "rmse"), ("mae", "mae")):
            s, c = cache[key][fld]; sb, cb = cache[base_key][fld]
            tot = s.sum() / c.sum(); totb = sb.sum() / cb.sum()
            f = (lambda x: np.sqrt(x)) if nm == "rmse" else (lambda x: x)
            r[nm] = f(tot); r[nm + "_base"] = f(totb); r[nm + "_ratio"] = f(tot) / f(totb)
            bs = (W @ s) / np.maximum(W @ c, 1e-9); bb = (W @ sb) / np.maximum(W @ cb, 1e-9)
            ratio = f(bs) / f(bb)
            r[nm + "_ratio_lo"], r[nm + "_ratio_hi"] = np.nanpercentile(ratio, [2.5, 97.5])
            r[nm + "_logratio_se"] = np.nanstd(np.log(ratio), ddof=1)
        s, c = cache[key]["bias"]
        r["bias"] = s.sum() / c.sum()
        s2, c2 = cache[key]["bias2"]
        r["rms_seed_bias"] = np.sqrt(s2.sum() / c2.sum())  # root-mean-square over targets of the seed-level (fixed model) bias
        r["sd_part"] = np.sqrt(max(r["rmse"] ** 2 - r["rms_seed_bias"] ** 2, 0))
        sc, cc = cache[key]["cover"]
        r["coverage95"] = sc.sum() / cc.sum() if cc.sum() > 0 else np.nan
        sh, ch = cache[key]["halfwidth"]
        r["ci_halfwidth"] = sh.sum() / ch.sum() if ch.sum() > 0 else np.nan
        r["n_draws"] = int(max(int(z["ndraw"][list(map(str, z["keys"])).index(key)]) for z in zs if key in list(map(str, z["keys"]))))
        r["is_oracle"] = est.startswith("oracle")
        r["B"] = B  # regime-level bias: mean signed error over targets
        rows.append(r)
df = pd.DataFrame(rows)
df.to_csv(outcsv, index=False)
print(len(df), "rows ->", outcsv)
