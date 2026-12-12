"""Published / repository baselines on the same splits and k grid. Output schema as run.py (design='pub').
Methods: anchor (Anchor Points weighted, repo implementation), pirt (tinyBenchmarks-style, own low-rank logistic IRT fit, anchors by
k-means on item parameters, lambda=k/n as in the repo), dopt (repo double-optimize), sortsearch (repo sort-and-search, 'sum'),
lasso (lasso-path selection of k items, same objective as the repo, path via LARS), pcaproj (fixed source PCA + ridge projection of the
target's coreset; simplified from the repo's joint iterative imputation), metalite (IRT-information item selection + GAM; simplified).
usage: python src/run_published.py --bench gpqa --splits A --methods anchor,pirt --R 3
"""
import argparse, os, sys, time, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from data import load_bench, make_splits
import methods as M
from run import rank_metrics
from sklearn.cluster import KMeans
from sklearn.linear_model import lars_path


def m_anchor(si, Ys, Yt, k, seed):
    from third_party.benchpred.anchor_points import AnchorPointsWeightedPred
    mdl = AnchorPointsWeightedPred().fit(Ys, k, seed=seed)
    idx = np.array(mdl.compressed_data_indices)
    return mdl.predict(Yt[:, idx])


def m_pirt(si, Ys, Yt, k, seed):
    A, b = si.irt
    X = np.hstack([A, b[:, None]])
    km = KMeans(k, n_init=1, random_state=seed).fit(X)
    d = ((km.cluster_centers_[:, None, :] - X[None]) ** 2).sum(-1) if X.shape[0] * k < 5e6 else None
    if d is None:
        from sklearn.metrics.pairwise import pairwise_distances
        d = pairwise_distances(km.cluster_centers_, X) ** 2
    idx = np.unique(d.argmin(1))
    n = Ys.shape[1]
    st = M.fit_ability(A[idx], b[idx], Yt[:, idx].astype(float), lam=1.0)
    P = M.sigmoid(st @ A.T + b[None, :])
    unseen = np.setdiff1d(np.arange(n), idx)
    lam = len(idx) / n
    return lam * Yt[:, idx].mean(1) + (1 - lam) * P[:, unseen].mean(1)


def m_dopt(si, Ys, Yt, k, seed):
    from third_party.benchpred.double_optimize import DoubleOptimizePred
    mdl = DoubleOptimizePred().fit(Ys.astype(np.float32), k, seed=seed)
    return mdl.predict(Yt[:, mdl.compressed_data_indices])


def m_sortsearch(si, Ys, Yt, k, seed):
    from third_party.benchpred.sort_search import SortAndSearch
    mdl = SortAndSearch("sum")
    mdl.fit(Ys, k, seed=seed)
    return mdl.predict(Yt[:, mdl.get_coreset()])


def m_lasso(si, Ys, Yt, k, seed):
    X = Ys - Ys.mean(0)
    y = Ys.mean(1) - Ys.mean()
    alphas, active, coefs = lars_path(X.astype(np.float64), y, method="lasso", max_iter=4 * k)
    nz = (coefs != 0).sum(0)
    j = np.where(nz <= k)[0][-1]
    beta = coefs[:, j]
    idx = np.nonzero(beta)[0]
    # intercept as sklearn Lasso fit_intercept: mean(y) - mean(X) @ beta  (X here is raw Ys)
    b0 = Ys.mean(1).mean() - Ys.mean(0)[idx] @ beta[idx]
    return Yt[:, idx] @ beta[idx] + b0


def m_pcaproj(si, Ys, Yt, k, seed, ranks=(2, 5, 10, 20)):
    rng = np.random.RandomState(seed)
    n = Ys.shape[1]
    idx = rng.permutation(n)[:k]
    mu = Ys.mean(0)
    Z = Ys - mu
    U, S, Vt = np.linalg.svd(Z, full_matrices=False)
    # inner leave-model-out choice of rank (on sources only)
    m = Ys.shape[0]
    val = rng.permutation(m)[: max(2, m // 4)]
    best, br = None, None
    for r in ranks:
        if r >= m - len(val):
            continue
        tr = np.setdiff1d(np.arange(m), val)
        mu_t = Ys[tr].mean(0)
        _, S2, Vt2 = np.linalg.svd(Ys[tr] - mu_t, full_matrices=False)
        W = Vt2[:r].T
        pred = _pca_est(W, mu_t, idx, Ys[val][:, idx])
        e = np.mean(np.abs(pred - Ys[val].mean(1)))
        if best is None or e < best:
            best, br = e, r
    W = Vt[:br].T
    return _pca_est(W, mu, idx, Yt[:, idx])


def _pca_est(W, mu, idx, Yc, ridge=1.0):
    Wi = W[idx]
    A = Wi.T @ Wi + ridge * np.eye(W.shape[1])
    z = np.linalg.solve(A, Wi.T @ (Yc - mu[idx]).T).T
    return (mu + z @ W.T).mean(1)


def m_metalite(si, Ys, Yt, k, seed):
    from pygam import LinearGAM, s
    A, b = si.irt
    d = A.shape[1]
    # expected Fisher information over the source ability distribution (low-rank 2PL), select top-k items
    th, A1, b1 = si.fit_irt(Ys, 1, seed=seed) if d != 1 else (None, A, b)
    if th is None:
        pass
    else:
        A, b = A1, b1
    # abilities of sources from the 1-d fit: use MAP on all items
    th_s = M.fit_ability(A, b, Ys.astype(float), lam=1.0)
    P = M.sigmoid(th_s @ A.T + b[None, :])
    info = ((A[:, 0] ** 2)[None, :] * P * (1 - P)).mean(0)
    idx = np.argsort(-info)[:k]
    sub_s = Ys[:, idx].mean(1)
    th_c = M.fit_ability(A[idx], b[idx], Ys[:, idx].astype(float), lam=1.0)[:, 0]
    Xs = np.stack([sub_s, th_c], 1)
    gam = LinearGAM(s(0) + s(1)).gridsearch(Xs, Ys.mean(1), lam=np.logspace(-2, 2, 5), progress=False)
    st = M.fit_ability(A[idx], b[idx], Yt[:, idx].astype(float), lam=1.0)[:, 0]
    return gam.predict(np.stack([Yt[:, idx].mean(1), st], 1))


METHODS = dict(anchor=(m_anchor, 3), pirt=(m_pirt, 3), dopt=(m_dopt, 3), sortsearch=(m_sortsearch, 1),
               lasso=(m_lasso, 1), pcaproj=(m_pcaproj, 3), metalite=(m_metalite, 1))


def run_split(bench, sp, Y, ks, methods, seed, out_dir):
    Ys, Yt = Y[sp["src"]], Y[sp["tgt"]]
    T, n = Yt.shape
    acc = Yt.mean(1)
    t0 = time.time()
    si = M.SourceInfo(Ys, seed=seed, cache=os.path.join(os.environ.get('BENCH_CACHE', '/hutian/cache'), f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}__s{seed}.irt.jbl"))
    rows_t, rows_r, done = [], [], {}
    for k in ks:
        if k >= n:
            continue
        for mn in methods:
            f, Rm = METHODS[mn]
            try:
                est = np.stack([f(si, Ys.astype(np.float64), Yt.astype(np.float64), k, seed + r) for r in range(Rm)])
            except Exception as ex:  # record failures, never silently drop
                print("FAIL", bench, sp["split"], mn, k, repr(ex)[:200], flush=True)
                done.setdefault(mn, []).append((k, "FAIL " + repr(ex)[:100]))
                continue
            err = est - acc[None, :]
            bias, mse = err.mean(0), (err ** 2).mean(0)
            for t in range(T):
                rows_t.append((bench, sp["split"], sp["fold"], "pub", mn, k, t, acc[t], bias[t], mse[t], Rm))
            spm, ktm, ov = rank_metrics(est, acc)
            for r in range(Rm):
                rows_r.append((bench, sp["split"], sp["fold"], "pub", mn, k, r, spm[r], ktm[r], ov[r]))
        print(f"{bench} {sp['split']}:{sp['fold']} k={k} {time.time()-t0:.0f}s", flush=True)
    dt = pd.DataFrame(rows_t, columns=["bench", "split", "fold", "design", "est", "k", "t", "acc", "bias", "mse", "R"])
    dr = pd.DataFrame(rows_r, columns=["bench", "split", "fold", "design", "est", "k", "draw", "spearman", "kendall", "top_overlap"])
    nm = f"{bench}__{sp['split'].replace(':','-')}__{sp['fold']}__pub"
    dt.to_parquet(os.path.join(out_dir, nm + "__target.parquet"))
    dr.to_parquet(os.path.join(out_dir, nm + "__rank.parquet"))
    json.dump(dict(bench=bench, split=sp["split"], fold=sp["fold"], methods=methods, failures=done, secs=time.time() - t0),
              open(os.path.join(out_dir, nm + "__meta.json"), "w"), default=str)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--splits", default="all")
    ap.add_argument("--ks", default="10,25,50,100,200")
    ap.add_argument("--methods", default=",".join(METHODS))
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="/hutian/results_raw")
    a = ap.parse_args()
    Y, names, info = load_bench(a.bench)
    sps = make_splits(a.bench, Y, names)
    if a.splits == "A":
        sps = [s for s in sps if s["split"].startswith(("random", "pool"))]
    elif a.splits == "B":
        sps = [s for s in sps if not s["split"].startswith(("random", "pool"))]
    elif a.splits != "all":
        want = []
        for x in a.splits.split(","):
            nm_, _, f_ = x.rpartition(":")
            want.append((nm_, f_) if f_.isdigit() else (x, "0"))
        sps = [s for s in sps if (s["split"], str(s["fold"])) in want]
    for sp in sps:
        nm = f"{a.bench}__{sp['split'].replace(':','-')}__{sp['fold']}__pub__meta.json"
        if os.path.exists(os.path.join(a.out, nm)):
            print("skip", nm); continue
        run_split(a.bench, sp, Y, [int(x) for x in a.ks.split(",")], a.methods.split(","), a.seed, a.out)
