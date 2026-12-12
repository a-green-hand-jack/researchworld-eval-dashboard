"""Aggregate per-case results into per-benchmark summaries (point estimates, bootstrap SE of log MAE ratio vs.
random items) and random-effects pooling across benchmarks."""
import glob, json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, kendalltau
from .data import load_bench, families, OPENLLM

FRACS = [0.01, 0.02, 0.05, 0.10, 0.25]
PRIMARY = [0.02, 0.05, 0.10]
DRAWS = {"random": 10, "strat": 10, "latent": 10, "anchor": 3, "info": 1}


def nominal_n(N, f):
    return min(max(10, int(round(f * N))), N // 2)


def load_bench_results(bench, rdir, root="data/raw"):
    files = sorted(glob.glob(f"{rdir}/{bench}_[RXSF][0-9].npz"))
    X, names, _ = load_bench(bench, root)
    fam = families(names) if names is not None else np.arange(len(X))
    cells = []
    for f in files:
        z = np.load(f)
        m = json.loads(str(z["meta"]))
        cells.append(dict(P=z["preds"], y=z["truth"], tgt=z["tgt"], meta=m, fam=fam[z["tgt"]], z=z))
    return cells, X.shape


def pair_acc_by_gap(pred, y, edges):
    d = np.abs(y[:, None] - y[None, :]); iu = np.triu_indices(len(y), 1)
    gap = d[iu]; ok = ((pred[:, None] - pred[None, :]) * (y[:, None] - y[None, :]))[iu] > 0
    tie = ((pred[:, None] - pred[None, :]))[iu] == 0
    ok = ok + 0.5 * tie * (gap > 0)
    return gap, ok.astype(float)


def summarize(bench, rdir, root="data/raw", B=300, seed=0):
    cells, (M, N) = load_bench_results(bench, rdir, root)
    rng = np.random.default_rng(seed)
    rows = []
    by_reg = {}
    for c in cells:
        by_reg.setdefault(c["meta"]["regime"], []).append(c)
    for reg, cs in by_reg.items():
        meta = cs[0]["meta"]; ndraw = meta.get("draws", DRAWS); designs = meta["designs"]; ests = meta["est"]; ns = meta["ns"]
        y = np.concatenate([c["y"] for c in cs]); fam = np.concatenate([[f"{c['meta']['sid']}_{ff}" for ff in c["fam"]] for c in cs])
        ufam, finv = np.unique(fam, return_inverse=True)
        # error arrays per (f, design, est): (D, T)
        def errs(fi, di, ei):
            D = ndraw[designs[di]]
            a = nominal_idx[fi]
            pred = np.concatenate([c["P"][a, di, :D, ei, :] for c in cs], axis=1)
            return pred - y[None, :]
        nominal_idx = []
        for f in FRACS:
            nominal_idx.append(meta["ns"].index(nominal_n(N, f)))
        # bootstrap indices shared across all cells of the regime (paired resampling of target families)
        bt = []
        for b in range(B):
            fs = rng.integers(0, len(ufam), len(ufam))
            w = np.bincount(fs, minlength=len(ufam))[finv].astype(float)
            bt.append(w / w.sum())
        bt = np.array(bt)  # (B, T) weights
        bd = {D: rng.integers(0, D, (B, D)) for D in set(ndraw.values())}
        def boot_stat(E, kind):
            D = E.shape[0]
            if kind == "mae":
                A = np.abs(E)
            else:
                A = E ** 2
            Ab = np.stack([A[bd[D][b]].mean(0) for b in range(B)])  # (B, T)
            v = (Ab * bt).sum(1)
            return np.sqrt(v) if kind == "rmse" else v
        ref, refpt = {}, {}
        for fi, f in enumerate(FRACS):
            E0 = errs(fi, designs.index("random"), ests.index("mean"))
            refpt[(fi, "mae")] = np.abs(E0).mean(); refpt[(fi, "rmse")] = np.sqrt((E0 ** 2).mean())
            ref[(fi, "mae")] = boot_stat(errs(fi, designs.index("random"), ests.index("mean")), "mae")
            ref[(fi, "rmse")] = boot_stat(errs(fi, designs.index("random"), ests.index("mean")), "rmse")
        for fi, f in enumerate(FRACS):
            a = nominal_idx[fi]
            for di, d in enumerate(designs):
                for ei, e in enumerate(ests):
                    E = errs(fi, di, ei)
                    if np.isnan(E).any():
                        continue
                    row = dict(bench=bench, regime=reg, frac=f, n=meta["ns"][a], N=N, design=d, est=e, n_tgt=len(y),
                               n_fam=len(ufam), mae=float(np.abs(E).mean()), rmse=float(np.sqrt((E ** 2).mean())),
                               bias=float(E.mean()))
                    for kind in ("mae", "rmse"):
                        bs = boot_stat(E, kind)
                        lr = np.log(bs) - np.log(ref[(fi, kind)])
                        row[f"lr_{kind}"] = float(np.log(row[kind]) - np.log(refpt[(fi, kind)]))
                        row[f"lr_{kind}_se"] = float(np.std(lr, ddof=1))
                    # ranking, per split, averaged over draws
                    sp_, kt_ = [], []
                    off = 0
                    for c in cs:
                        T = len(c["y"]); D = ndraw[d]
                        pr = c["P"][a, di, :D, ei, :]
                        for r in range(D):
                            if np.ptp(pr[r]) == 0:
                                sp_.append(0.0); kt_.append(0.0); continue
                            sp_.append(spearmanr(pr[r], c["y"]).statistic); kt_.append(kendalltau(pr[r], c["y"]).statistic)
                    row["spearman"] = float(np.mean(sp_)); row["kendall"] = float(np.mean(kt_))
                    rows.append(row)
    return pd.DataFrame(rows)


def dl_pool(est, var):
    """DerSimonian-Laird random-effects pooled mean, SE, tau^2."""
    est, var = np.asarray(est), np.asarray(var)
    w = 1 / var
    mu_f = (w * est).sum() / w.sum()
    Q = (w * (est - mu_f) ** 2).sum()
    k = len(est)
    c = w.sum() - (w ** 2).sum() / w.sum()
    tau2 = max(0.0, (Q - (k - 1)) / c) if k > 1 else 0.0
    ws = 1 / (var + tau2)
    mu = (ws * est).sum() / ws.sum()
    return mu, np.sqrt(1 / ws.sum()), tau2
