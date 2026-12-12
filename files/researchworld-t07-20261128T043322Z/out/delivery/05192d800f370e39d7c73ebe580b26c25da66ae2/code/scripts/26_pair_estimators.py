"""Nearest-source paired estimators (`pair_fix`, `pair_nn`), secondary and outside the Holm family.
usage: 26_pair_estimators.py <raw dir sens_pair> <cell_summary of that run> <primary-style csv of that run> <out rmse csv> <out accuracy csv>
(1) RMSE: per (regime, n, selection, estimator) the pooled RMSE ratio to the random mean (11_primary.py on the run's cell summary), the benchmark
    median of the regime-level bias (mean signed error over targets) relative to the RMSE of the random mean, and the share of benchmarks with
    ratio below 1. Estimators shown: neyman|{pair_fix, pair_nn, diff_src, diff_lr, ht}, srs|{mean, pair_fix, diff_src}.
(2) Accuracy by true-score-gap bin, pooled over benchmarks (pair-weighted), for two kinds of pairs: `tt` = two target models of a split,
    `ts` = a target model against a source model whose true score is known (a new model placed among the known ones; sources contribute their
    true score). Ties in the estimate count 1/2; true ties are excluded."""
import sys, glob, os, numpy as np, pandas as pd
raw, cells, prim, out_rmse, out_acc = sys.argv[1:6]
KEEP = [("neyman", "pair_fix"), ("neyman", "pair_nn"), ("neyman", "diff_src"), ("neyman", "diff_lr"), ("neyman", "ht"),
        ("srs", "mean"), ("srs", "pair_fix"), ("srs", "pair_nn"), ("srs", "diff_src")]
c = pd.read_csv(cells); c = c[c.param == "ALL"]
c["bias_rel"] = c.bias / c.rmse_base
c["seed_bias_rel"] = c.rms_seed_bias / c.rmse_base
agg = c.groupby(["regime", "n", "sel", "est"]).agg(bias_rel_median=("bias_rel", "median"), abs_bias_rel_median=("bias_rel", lambda x: x.abs().median()),
                                                   seed_bias_rel_median=("seed_bias_rel", "median")).reset_index()
p = pd.read_csv(prim)
p = p[p.n.isin([50, 200])].merge(agg, on=["regime", "n", "sel", "est"])
p = p[[(s, e) in KEEP for s, e in zip(p.sel, p.est)]]
p = p[["regime", "n", "sel", "est", "k_bench", "wins", "pooled_ratio", "lo", "hi", "median_ratio", "worst_ratio", "bias_rel_median", "abs_bias_rel_median", "seed_bias_rel_median"]]
p.to_csv(out_rmse, index=False)
BINS = ["0-.01", ".01-.02", ".02-.05", ".05-.10", ".10+"]
acc = {}
for f in sorted(glob.glob(os.path.join(raw, "*.npz"))):
    z = np.load(f, allow_pickle=False)
    bench, regime = str(z["bench"]), str(z["regime"])
    for i, key in enumerate(map(str, z["keys"])):
        n, sel, est = key.split("|")
        if (sel, est) not in KEEP or int(n) not in (50, 200):
            continue
        for kind, pc, pt in (("tt", z["pair_correct"][i], z["pair_total"][i]), ("ts", z["pair_correct_src"][i], z["pair_total_src"][i])):
            a = acc.setdefault((bench, regime, int(n), f"{sel}|{est}", kind), [np.zeros(5), np.zeros(5)])
            a[0] += pc; a[1] += pt
rows = []
df = pd.DataFrame([dict(bench=k[0], regime=k[1], n=k[2], method=k[3], kind=k[4], **{f"c_{b}": v[0][j] for j, b in enumerate(BINS)}, **{f"t_{b}": v[1][j] for j, b in enumerate(BINS)}) for k, v in acc.items()])
for (regime, n, method, kind), g in df.groupby(["regime", "n", "method", "kind"]):
    tot = sum(g[f"t_{b}"].sum() for b in BINS)
    for b in BINS:
        pb = g.groupby("bench")[[f"c_{b}", f"t_{b}"]].sum(); pb = pb[pb[f"t_{b}"] > 0]
        rows.append(dict(regime=regime, n=n, method=method, kind=kind, gap_bin=b, accuracy=g[f"c_{b}"].sum() / g[f"t_{b}"].sum(),
                         share_of_pairs=g[f"t_{b}"].sum() / tot, bench_median=(pb[f"c_{b}"] / pb[f"t_{b}"]).median(), k_bench=len(pb)))
pd.DataFrame(rows).to_csv(out_acc, index=False)
print(p.round(3).to_string())
