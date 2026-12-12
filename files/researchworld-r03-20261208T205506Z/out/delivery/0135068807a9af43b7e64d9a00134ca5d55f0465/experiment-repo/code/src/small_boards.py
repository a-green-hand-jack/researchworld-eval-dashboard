"""Exhaustive selection study on small boards (N <= 10): every target set T of size nT and every
subset S of the pool P=complement(T) is evaluated, so that expected random-S error, the hindsight-oracle
best subset (upper bound of what selection can achieve), the training-selected exhaustive wrapper and the
label-free variance-greedy selector are all exact, not sampled.
Out-of-fold: families are assigned at random to 5 outer folds; standardiser, factor model (rank by parallel
analysis) and every training-based choice use training families only.
usage: python3 -I small_boards.py BOARD OUT_DIR [--n-folds 5] [--seed 0]
Output: parquet with per (T, k, selector, imputer, family) summed squared error (score points and standardised)."""
import sys, os, itertools, argparse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import core

ap = argparse.ArgumentParser()
ap.add_argument("board"); ap.add_argument("out"); ap.add_argument("--n-folds", type=int, default=5)
ap.add_argument("--seed", type=int, default=0); ap.add_argument("--boards-dir", default="results/boards")
a = ap.parse_args()
X = pd.read_csv(f"{a.boards_dir}/{a.board}_scores.csv", index_col=0).values
fam = pd.read_csv(f"{a.boards_dir}/{a.board}_models.csv").family.values
M, N = X.shape
nT = 2 if N <= 6 else 3
rng = np.random.default_rng(a.seed)
uf = np.unique(fam)
fold_of = dict(zip(uf, rng.permutation(len(uf)) % a.n_folds))
fold = np.array([fold_of[f] for f in fam])
IMPS = ["offset", "ridge", "knn", "fa"]
rows = []                                  # (T, k, selector, imputer, family, sse_std, sse_pts, n)
acc = {}                                   # (T, k, sel, imp) -> (M,) per-model mse arrays (std, pts) for S chosen/averaged
for T in itertools.combinations(range(N), nT):
    T = np.array(T); P = np.setdiff1d(np.arange(N), T)
    pooled = {}                            # (k, imp) -> array over subsets of per-model (std, pts) mse
    sel_choice = {}                        # (k, selector-in-fold) -> chosen subset per fold
    for k in range(1, len(P) + 1):
        subs = np.array(list(itertools.combinations(P, k)))     # n_sub x k
        for imp in IMPS + ["colmean"]:
            pass
        mse_std = {imp: np.full((len(subs), M), np.nan) for imp in IMPS}
        mse_pts = {imp: np.full((len(subs), M), np.nan) for imp in IMPS}
        wrap_mse = {imp: np.full(M, np.nan) for imp in IMPS}; wrap_pts = {imp: np.full(M, np.nan) for imp in IMPS}
        ours_mse = {imp: np.full(M, np.nan) for imp in IMPS}; ours_pts = {imp: np.full(M, np.nan) for imp in IMPS}
        for f in range(a.n_folds):
            te, tr = np.where(fold == f)[0], np.where(fold != f)[0]
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
            Ztr, Zte = (X[tr] - mu) / sd, (X[te] - mu) / sd
            r_hat, _ = core.parallel_analysis(Ztr, np.random.default_rng([a.seed, f]), n_perm=20)
            B, psi = core.fit_fa(Ztr, r_hat)
            _, _, Vt = np.linalg.svd(Ztr, full_matrices=False)
            ctx = dict(B=B, psi=psi, V=Vt[:r_hat].T)
            # training-selected exhaustive wrapper: min LOO ridge SSE on training rows over all subsets
            Zs = np.stack([Ztr[:, s] for s in subs])
            sse = core.ridge_loo_sse(Zs, np.broadcast_to(Ztr[:, T], (len(subs),) + Ztr[:, T].shape), (0.3, 3.0, 30.0)).min(-1)
            w = subs[int(np.argmin(sse))][None]
            og = np.array([core.greedy_variance_order(B, psi, P, T, k)])      # label-free ours (PA rank)
            for imp in IMPS:
                fn = core.IMPUTERS[imp]
                pr = fn(subs, Ztr, Zte, T, ctx)                               # n_sub m nT
                err = pr - Zte[:, T][None]
                mse_std[imp][:, te] = (err ** 2).mean(-1); mse_pts[imp][:, te] = ((err * sd[T]) ** 2).mean(-1)
                for S, ms, mp in ((w, wrap_mse, wrap_pts), (og, ours_mse, ours_pts)):
                    pe = fn(S, Ztr, Zte, T, ctx)[0] - Zte[:, T]
                    ms[imp][te] = (pe ** 2).mean(-1); mp[imp][te] = ((pe * sd[T]) ** 2).mean(-1)
        # k = 0 baseline stored once
        for imp in IMPS:
            tot = mse_pts[imp].mean(1)
            best = int(np.argmin(tot)); worst = int(np.argmax(tot))
            for name, (s_, p_) in {"random": (mse_std[imp].mean(0), mse_pts[imp].mean(0)),
                                   "oracle": (mse_std[imp][best], mse_pts[imp][best]),
                                   "worst": (mse_std[imp][worst], mse_pts[imp][worst]),
                                   "wrapper_exh": (wrap_mse[imp], wrap_pts[imp]),
                                   "ours": (ours_mse[imp], ours_pts[imp])}.items():
                for fm in uf:
                    ix = fam == fm
                    rows.append((tuple(T), k, name, imp, fm, s_[ix].sum(), p_[ix].sum(), int(ix.sum())))
    # k = 0 reference (column mean) per T
    for fm in uf:
        ix = fam == fm
        e0 = np.zeros(M)
        sse_std = np.empty(M); sse_pts = np.empty(M)
        for f in range(a.n_folds):
            te, tr = np.where(fold == f)[0], np.where(fold != f)[0]
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
            sse_std[te] = (((X[te][:, T] - mu[T]) / sd[T]) ** 2).mean(1)
            sse_pts[te] = ((X[te][:, T] - mu[T]) ** 2).mean(1)
        rows.append((tuple(T), 0, "none", "colmean", fm, sse_std[ix].sum(), sse_pts[ix].sum(), int(ix.sum())))
df = pd.DataFrame(rows, columns=["T", "k", "selector", "imputer", "family", "sse_std", "sse_pts", "n"])
df["T"] = df["T"].astype(str)
os.makedirs(a.out, exist_ok=True)
df.to_parquet(f"{a.out}/{a.board}__small.parquet")
tab = df.groupby(["selector", "imputer", "k"]).apply(lambda g: np.sqrt(g.sse_pts.sum() / g.n.sum())).unstack("k")
print(tab.round(2).to_string())
