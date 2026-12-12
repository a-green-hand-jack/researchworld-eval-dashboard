"""Adaptive reference (appendix table A3): the target is queried sequentially, which is outside the one-shot comparison.
For each held-out split of results/raw the source-fitted latent-factor model of the frozen `irt0` setting (hyper-parameters read from the
raw cube's meta: model class and prior scale, chosen on sources only) is used for computerised adaptive testing: start at the prior mean,
query the unqueried item with the largest Bayesian D-optimal information  p(1-p) v' H^{-1} v  at the current MAP ability, update the MAP
ability, repeat until n items have been queried (n = the one-shot budget). Prediction = (observed correct + sum over unqueried items of the
predicted probability) / N. The number of target queries is n, the same as for the one-shot methods. Output: per (benchmark, regime, n/N)
the MAE of the adaptive predictor, of the n-random-items mean and of the frozen `ours`, with a family bootstrap interval of the log ratio
adaptive / random. python3 code/scripts/adaptive_reference.py BENCH [BENCH ...] --out results/adaptive_raw"""
import argparse, os, sys, time, pickle
import numpy as np, torch
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems.cells import load_cells, nominal_n, PRIMARY
from fewitems.estimators import CLASSES
from fewitems.irt import fit_lf

ap = argparse.ArgumentParser()
ap.add_argument("benchmarks", nargs="+"); ap.add_argument("--raw", default="results/raw"); ap.add_argument("--root", default="data/raw")
ap.add_argument("--out", default="results/adaptive_raw"); ap.add_argument("--freeze", default="results/freeze.json")
ap.add_argument("--threads", type=int, default=2); ap.add_argument("--B", type=int, default=500)
a = ap.parse_args()
torch.set_num_threads(a.threads)


def cat_run(m, Y, prior_scale, checkpoints, iters=2):
    """Y (T, N) full target rows (only the queried entries are ever read). Returns {n: predicted accuracy (T,)}."""
    T, N = Y.shape
    k = m.k
    P = m.prior_precision(prior_scale)
    th = m.mu.expand(T, -1).clone()
    Yt = torch.as_tensor(Y, dtype=torch.float32)
    asked = torch.zeros(T, N, dtype=torch.bool)
    out = {}
    V, b = m.V, m.b
    ar = torch.arange(T)
    for step in range(1, max(checkpoints) + 1):
        p = torch.sigmoid(th @ V.T + b)                              # (T, N)
        W = (p * (1 - p)) * asked
        H = torch.einsum("tn,nk,nl->tkl", W, V, V) + P               # posterior precision
        Hinv = torch.linalg.inv(H)
        q = torch.einsum("nk,tkl,nl->tn", V, Hinv, V) * p * (1 - p)  # information gain of each item
        q = q.masked_fill(asked, -1.0)
        j = q.argmax(1)
        asked[ar, j] = True
        for _ in range(iters):                                       # Newton steps for the MAP ability on the queried items
            p = torch.sigmoid(th @ V.T + b)
            g = ((Yt - p) * asked) @ V - (th - m.mu) @ P
            W = (p * (1 - p)) * asked
            H = torch.einsum("tn,nk,nl->tkl", W, V, V) + P
            th = th + torch.linalg.solve(H, g.unsqueeze(-1)).squeeze(-1).clamp(-3, 3)
        if step in checkpoints:
            p = torch.sigmoid(th @ V.T + b)
            out[step] = ((Yt * asked).sum(1) + (p * ~asked).sum(1)).numpy() / N
    return out


fz = __import__("json").load(open(a.freeze))
os.makedirs(a.out, exist_ok=True)
for bench in a.benchmarks:
    f_out = f"{a.out}/{bench}.pkl"
    if os.path.exists(f_out):
        continue
    t0 = time.time()
    X, names, nd, fam_all, by = load_cells(bench, a.raw, a.root)
    N = X.shape[1]
    res = {}
    for reg, cs in by.items():
        meta0 = cs[0]["meta"]; ns = meta0["ns"]; designs = meta0["designs"]; ests = meta0["est"]
        grid = {f: nominal_n(N, f) for f in PRIMARY}
        err_ad = {f: [] for f in PRIMARY}; err_rand = {f: [] for f in PRIMARY}; err_ours = {f: [] for f in PRIMARY}
        fam, ys = [], []
        for c in cs:
            ci, pr = c["meta"]["hp"]["irt0"]
            cls, kdim = CLASSES[ci]
            m = fit_lf(X[c["src"]], kdim, rasch=(cls == "rasch"), iters=c["meta"]["iters"], seed=0)
            out = cat_run(m, X[c["tgt"]], pr, sorted(set(grid.values())))
            y = c["y"]
            d_od, e_od = fz["ours"].split("/"); d_r = designs.index("random"); d_o = designs.index(d_od)
            for f, n in grid.items():
                ia = ns.index(n)
                err_ad[f].append(np.abs(out[n] - y))
                err_rand[f].append(np.abs(c["P"][ia, d_r, :, ests.index("mean")] - y)); err_rand[f][-1] = np.nanmean(err_rand[f][-1], 0)   # draw-averaged |error| per target
                err_ours[f].append(np.nanmean(np.abs(c["P"][ia, d_o, :, ests.index(e_od)] - y), 0))
            fam += [f"{c['meta']['sid']}_{ff}" for ff in fam_all[c["tgt"]]]; ys.append(y)
        fam = np.array(fam); uf, finv = np.unique(fam, return_inverse=True)
        rng = np.random.default_rng(0)
        W = np.stack([np.bincount(rng.integers(0, len(uf), len(uf)), minlength=len(uf))[finv] for _ in range(a.B)]).astype(float)
        W /= W.sum(1, keepdims=True)
        for f, n in grid.items():
            ea, er, eo = (np.concatenate(v) for v in (err_ad[f], err_rand[f], err_ours[f]))
            lr = np.log(ea.mean() / er.mean()); lrs = np.log((W @ ea) / (W @ er))
            lo_ = np.log(eo.mean() / er.mean()); los = np.log((W @ eo) / (W @ er))
            res[(reg, f)] = dict(benchmark=bench, regime=reg, n_over_N=f, n=n, N=N, n_queries=n, n_targets=len(ea), n_families=len(uf),
                                 mae_adaptive=float(ea.mean()), mae_random_mean=float(er.mean()), mae_ours=float(eo.mean()),
                                 lr_adaptive=float(lr), lr_adaptive_se=float(lrs.std(ddof=1)), lr_ours=float(lo_), lr_ours_se=float(los.std(ddof=1)),
                                 ours=fz["ours"], code_revision=meta0["code_revision"])
    pickle.dump(list(res.values()), open(f_out, "wb"))
    print(f"HUTIAN_DONE adaptive {bench} {time.time()-t0:.0f}s", flush=True)
