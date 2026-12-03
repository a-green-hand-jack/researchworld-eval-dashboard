"""Paired contrasts (same splits, draws and targets) between two cells, and the coverage table.
usage: 22_paired_contrasts.py <raw dir> <cell_summary.csv> <out contrasts csv> <out coverage csv> [B]
Contrast = pooled RMSE(A) / pooled RMSE(B) per benchmark, family-clustered bootstrap (the same cluster weights for A and B, so the
interval is paired); across benchmarks a DerSimonian-Laird random-effects mean of the log ratios, as in 11_primary.py.
`margin` = the larger of hi and 1/lo of the pooled interval: the ratio, in either direction, that the 95% interval excludes.
Coverage table: mean and worst benchmark-level 95% interval coverage (cell_summary, param ALL) per regime x n for the estimators with an interval."""
import sys, os, glob, numpy as np, pandas as pd
from scipy import stats
raw, cellcsv, outc, outcov = sys.argv[1:5]
B = int(sys.argv[5]) if len(sys.argv) > 5 else 1000
rng = np.random.default_rng(1)
N_LIST = (50, 200)
PAIRS = [("strat|ht", "neyman|diff_src"), ("neyman|diff_lr", "neyman|diff_src"), ("neyman|ht", "neyman|diff_src")]
PILOT = ("bbh", "ifeval", "gsm")
groups = {}
for f in sorted(glob.glob(os.path.join(raw, "*.npz"))):
    z = np.load(f, allow_pickle=False)
    groups.setdefault((str(z["bench"]), str(z["regime"])), []).append({k: z[k] for k in z.files})
rows = []
for (bench, regime), zs in sorted(groups.items()):
    fam = []
    for z in zs:
        T = len(z["theta"])
        fam += list(z["tgt_family"]) if len(z["tgt_family"]) else [f"{z['split_id']}#{i}" for i in range(T)]
    ucl, cl = np.unique(np.array(fam), return_inverse=True)
    C = len(ucl)
    idx = rng.integers(0, C, size=(B, C))
    W = np.zeros((B, C))
    for b in range(B):
        np.add.at(W[b], idx[b], 1)

    def sums(key):
        s = np.zeros(C); c = np.zeros(C); off = 0
        for z in zs:
            T = len(z["theta"]); ks = list(map(str, z["keys"]))
            if key in ks:
                np.add.at(s, cl[off:off + T], z["mse"][ks.index(key)].astype(np.float64)); np.add.at(c, cl[off:off + T], 1)
            off += T
        return s, c
    for n in N_LIST:
        for a, b_ in PAIRS:
            ka, kb = f"{n}|{a}", f"{n}|{b_}"
            sa, ca = sums(ka); sb, cb = sums(kb)
            if ca.sum() == 0 or cb.sum() == 0 or not np.array_equal(ca, cb):
                continue
            ratio = np.sqrt((sa.sum() / ca.sum()) / (sb.sum() / cb.sum()))
            bs = np.sqrt(((W @ sa) / (W @ ca)) / ((W @ sb) / (W @ cb)))
            lo, hi = np.nanpercentile(bs, [2.5, 97.5])
            rows.append(dict(bench=bench, regime=regime, n=n, num=a, den=b_, ratio=ratio, lo=lo, hi=hi, logratio_se=np.nanstd(np.log(bs), ddof=1), n_clusters=int((ca > 0).sum())))
per = pd.DataFrame(rows)


def dl(lr, se):
    w = 1 / se ** 2; mu = (w * lr).sum() / w.sum(); Q = (w * (lr - mu) ** 2).sum(); k = len(lr)
    tau2 = max(0.0, (Q - (k - 1)) / (w.sum() - (w ** 2).sum() / w.sum())) if k > 1 else 0.0
    ws = 1 / (se ** 2 + tau2)
    return (ws * lr).sum() / ws.sum(), np.sqrt(1 / ws.sum()), tau2


pooled = []
for (regime, n, a, b_), g in per.groupby(["regime", "n", "num", "den"]):
    for tag, gg in (("all", g), ("without_pilot_exposed", g[~g.bench.isin(PILOT)])):
        if len(gg) < 2:
            continue
        lr = np.log(gg.ratio.values); se = np.maximum(gg.logratio_se.values, 1e-4)
        mu, sm, tau2 = dl(lr, se)
        lo, hi = np.exp(mu - 1.96 * sm), np.exp(mu + 1.96 * sm)
        pooled.append(dict(bench=f"POOLED_{tag}", regime=regime, n=n, num=a, den=b_, ratio=np.exp(mu), lo=lo, hi=hi, logratio_se=sm,
                           n_clusters=np.nan, k_bench=len(gg), tau=np.sqrt(tau2), margin=max(hi, 1 / lo), wins_num=int((gg.ratio < 1).sum())))
out = pd.concat([per.assign(k_bench=1), pd.DataFrame(pooled)], ignore_index=True)
out["B"] = B
out.to_csv(outc, index=False)
pd.set_option("display.width", 200)
print(pd.DataFrame(pooled).round(3).to_string())
c = pd.read_csv(cellcsv); c = c[(c.param == "ALL") & c.n.isin(N_LIST) & c.coverage95.notna()]
c["method"] = c.sel + "|" + c.est
cov = c.groupby(["regime", "n", "method"]).agg(k_bench=("bench", "nunique"), coverage_mean=("coverage95", "mean"), coverage_median=("coverage95", "median"),
                                              coverage_worst=("coverage95", "min"), n_below_090=("coverage95", lambda x: int((x < 0.90).sum())), halfwidth_mean=("ci_halfwidth", "mean")).reset_index()
worst = c.loc[c.groupby(["regime", "n", "method"]).coverage95.idxmin(), ["regime", "n", "method", "bench"]].rename(columns={"bench": "worst_bench"})
cov = cov.merge(worst, on=["regime", "n", "method"])
cov.to_csv(outcov, index=False)
print(cov[cov.method.isin(["neyman|diff_src", "neyman|diff_lr", "strat|ht"])].round(3).to_string())
