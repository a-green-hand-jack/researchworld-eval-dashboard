"""Held-out-model protocol. For each fold of held-out models: everything (standardisation, imputation, hyper-parameters,
benchmark selection) is fit on the training models only. A held-out model reveals its first k *available* benchmarks of
the selection ordering; every other benchmark it was actually evaluated on is a target."""
import numpy as np, pandas as pd, time
from .core import *
from .fa import fa_em, fa_cov

KS_DEFAULT = [1, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30]
SELS = ["random", "hub", "maxvar", "stratified", "pivqr", "medoids", "greedyA_fa", "greedyA_emp", "lomo_fa"]


def make_folds(groups, n_folds, scheme, rng, dates=None):
    M = len(groups)
    if scheme == "random":
        perm = rng.permutation(M)
        return [np.sort(perm[i::n_folds]) for i in range(n_folds)]
    if scheme == "group":
        g = np.array(groups)
        ug = rng.permutation(np.unique(g))
        # assign groups to folds balancing sizes (largest first)
        sizes = {u: (g == u).sum() for u in ug}
        folds = [[] for _ in range(n_folds)]
        load = [0] * n_folds
        for u in sorted(ug, key=lambda u: -sizes[u]):
            i = int(np.argmin(load)); folds[i].extend(np.where(g == u)[0]); load[i] += sizes[u]
        return [np.sort(np.array(f)) for f in folds]
    if scheme == "time":   # test fold = chronological block; training = strictly earlier models
        dts = np.array(dates)
        order = np.argsort(dts)
        order = order[~np.isnat(dts[order])]      # models without a submission date can be neither test nor train
        blocks = np.array_split(order, n_folds + 1)
        return [np.sort(b) for b in blocks[1:]]
    raise ValueError(scheme)


def _put(store, key, te, P, M, N):
    if key not in store: store[key] = np.full((M, N), np.nan, dtype=np.float32)
    store[key][te] = P


def spearman_table(ds, store):
    """per (sel, draw, pred, k): mean over benchmarks of Spearman(pred, true) across the held-out models (out-of-fold)."""
    from scipy.stats import spearmanr
    X = ds["X"]; out = []
    for key, P in store.items():
        rs = []
        for c in range(X.shape[1]):
            m = ~np.isnan(P[:, c]) & ~np.isnan(X[:, c])
            if m.sum() >= 15 and np.std(P[m, c]) > 0:
                rs.append(spearmanr(P[m, c], X[m, c])[0])
        out.append(key + (float(np.mean(rs)) if rs else np.nan, len(rs)))
    return pd.DataFrame(out, columns=["sel", "draw", "pred", "k", "spearman", "n_bench"])


def rank_corr(a, b):
    """Spearman correlation of two vectors (here: standardised predicted vs standardised true scores of one model over its targets) (NaN if fewer than 4 entries or a constant vector)."""
    if len(a) < 4: return np.nan
    from scipy.stats import rankdata
    ra, rb = rankdata(a), rankdata(b)
    if ra.std() == 0 or rb.std() == 0: return np.nan
    return float(np.corrcoef(ra, rb)[0, 1])


def err_stats(pred_raw, true_raw, tgt):
    e = pred_raw[tgt] - true_raw[tgt]
    return float((e ** 2).sum()), float(np.abs(e).sum()), len(tgt)


def tune(Xtr, ks, preds, seed, n_inner=5, n_draw=3, sd_out=None, fa_iters=100):
    """Inner CV on the training models: per predictor and k choose the hyper-parameter with lowest held-out error
    for random J of size k. Returns {pred: {k: hp}}."""
    rng = np.random.default_rng(seed)
    M, N = Xtr.shape
    perm = rng.permutation(M)
    err = {p: {hp: np.zeros(len(ks)) for hp in grid(p, N)} for p in preds}
    cnt = np.zeros(len(ks))
    for f in range(n_inner):
        va = perm[f::n_inner]; tr = np.setdiff1d(perm, va)
        mu, sd = standardise(Xtr[tr])
        fm = FoldModels((Xtr[tr] - mu) / sd, seed=seed, fa_iters=fa_iters)
        Zva = (Xtr[va] - mu) / sd
        for ki, k in enumerate(ks):
            if k >= N - 1: continue
            Js = []
            for i in range(len(va)):
                obs = np.where(~np.isnan(Zva[i]))[0]
                for d in range(n_draw):
                    if len(obs) <= k + 1: Js.append(None); continue
                    Js.append(rng.choice(obs, k, replace=False))
            for p in preds:
                for hp in grid(p, N):
                    mod = fm.get(p, hp)
                    se, n = 0.0, 0
                    for t, J in enumerate(Js):
                        if J is None: continue
                        i = t // n_draw
                        z = Zva[i]
                        tgt = np.setdiff1d(np.where(~np.isnan(z))[0], J)
                        pr = mod.predict(J, z[J])
                        # error in units of outer-train sd so folds/columns are comparable
                        se += (((pr[tgt] - z[tgt]) * sd[tgt] / sd_out[tgt]) ** 2).sum(); n += len(tgt)
                    err[p][hp][ki] += se / max(n, 1)
            if f == 0: cnt[ki] = 1
    best = {}
    for p in preds:
        best[p] = {}
        for ki, k in enumerate(ks):
            hps = grid(p, N)
            best[p][k] = hps[int(np.argmin([err[p][hp][ki] for hp in hps]))]
    return best


def run(ds, scheme="random", n_folds=10, seed=0, ks=KS_DEFAULT, n_rand=10, preds=PREDICTORS, sels=SELS,
        use_oracle=False, log=print, fa_iters=150, tune_preds=None, target_frac=None, max_train=None, target_type=None, hist_mask=None):
    X = ds["X"]; M, N = X.shape
    rng = np.random.default_rng(seed)
    types = ds.get("types")
    sels = [s for s in sels if not (s == "stratified" and types is None)]
    fixed_tgt = target_frac is not None or target_type is not None
    n_tgt = sum(t == target_type for t in types) if target_type is not None else (int(round(target_frac * N)) if target_frac is not None else 0)
    ks = [k for k in ks if k < N - 1 and k < N - n_tgt]     # a design of k benchmarks must fit in the non-target pool
    sparse = np.isnan(X).mean() > 0.2      # sparse matrix: orderings cover all benchmarks (the first k *available* ones are used)
    folds = make_folds(ds["groups"], n_folds, scheme, rng, ds.get("dates"))
    rows = []
    pred_store = {}     # (sel, draw, pred, k) -> M x N predictions (raw), NaN where not predicted
    for fi, te in enumerate(folds):
        t0 = time.time()
        if scheme == "time":
            tr = np.where(np.array(ds["dates"]) < np.array(ds["dates"])[te].min())[0]   # NaT compares False -> excluded
        else:
            tr = np.setdiff1d(np.arange(M), te)
        if max_train is not None and len(tr) > max_train:
            tr = np.sort(np.random.default_rng([seed, fi, 5]).choice(tr, max_train, replace=False))
        Xtr = X[tr]
        if hist_mask:      # sparser history: drop a fraction of the *training* cells (>= 8 observed per column kept); held-out models unchanged
            mr = np.random.default_rng([seed, fi, 13])
            drop = mr.random(Xtr.shape) < hist_mask
            Xtr = np.where(drop, np.nan, Xtr)
            X0 = X[tr]
            for c in np.where((~np.isnan(Xtr)).sum(0) < 8)[0]:
                back = np.where(drop[:, c] & ~np.isnan(X0[:, c]))[0]
                put = mr.choice(back, min(len(back), 8 - int((~np.isnan(Xtr[:, c])).sum())), replace=False)
                Xtr[put, c] = X0[put, c]
        mu, sd = standardise(Xtr)
        Ztr = (Xtr - mu) / sd
        fm = FoldModels(Ztr, seed=seed, fa_iters=fa_iters)
        hps = tune(Xtr, ks, preds, seed + fi, sd_out=sd, fa_iters=100)
        Zte = (X[te] - mu) / sd
        if target_type is not None:
            is_tgt = np.array([t == target_type for t in types])
        elif target_frac is not None:
            trg_rng = np.random.default_rng([seed, fi, 99])
            is_tgt = np.zeros(N, bool); is_tgt[trg_rng.choice(N, int(round(target_frac * N)), replace=False)] = True
        else:
            is_tgt = np.ones(N, bool)
        # orderings per (sel, draw) as function of k
        # the benchmarks a selector sees: all of them, or (fixed target set) only the non-target ones, so that every selector designs
        # its k benchmarks within the same pool and all are scored on the same targets
        idx = np.where(~is_tgt)[0] if fixed_tgt else np.arange(N)
        Np = len(idx)
        def orders(sel, k, draw):
            if sel == "random":
                return order_random(N, np.random.default_rng([seed, fi, draw, 7]))
            if sel in ("greedyA_fa", "greedyA_emp", "greedyA_tgt", "lomo_fa"):
                f = fm.fa[hps["fa"][k] if "fa" in hps else min(3, N // 2)]
            if sel == "hub": o = order_hub(fm.Xhat[:, idx])
            elif sel == "maxvar": o = order_maxvar(Xtr[:, idx])
            elif sel == "stratified": o = order_stratified(fm.Xhat[:, idx], [types[i] for i in idx], k)
            elif sel == "pivqr": o = order_pivqr(fm.Xhat[:, idx])
            elif sel == "medoids": o = order_medoids(fm.Xhat[:, idx], k, np.random.default_rng([seed, fi, k, 11]))
            elif sel == "greedyA_fa":
                o = greedy_A(fa_cov(f)[np.ix_(idx, idx)], Np if sparse else min(k + 8, Np))
            elif sel == "greedyA_tgt":     # design aimed at the target benchmarks (criterion = their conditional variance), candidates = pool
                C = fa_cov(f); crit = np.zeros(N, bool); crit[is_tgt] = True
                return greedy_A(C, min(k + 8, Np), avail=~is_tgt, crit=crit)
            elif sel == "greedyA_avail": return None      # per-model design among the benchmarks the model has (see below)
            elif sel == "greedyA_emp":
                o = greedy_A((fm.S_emp + 1e-6 * np.eye(N))[np.ix_(idx, idx)], min(k + 8, Np))
            elif sel == "lomo_fa":
                o = order_greedy_lomo(fm.Xhat[:, idx], (~np.isnan(Ztr[:, idx])).astype(float), Gaussian(f["mu"][idx], fa_cov(f)[np.ix_(idx, idx)]), min(k + 8, Np))
            else: raise KeyError(sel)
            return [int(idx[j]) for j in o]
        cache_order = {}; jcache = {}
        for sel in sels:
            nd = n_rand if sel == "random" else 1
            for draw in range(nd):
                for k in ks:
                    # nested policies: compute once for the largest k
                    key = (sel, draw, k if sel in ("medoids", "stratified", "greedyA_fa", "greedyA_tgt", "lomo_fa", "greedyA_avail") else -1)
                    if key not in cache_order:
                        cache_order[key] = orders(sel, k, draw)
                    order = cache_order[key]
                    for p in preds:
                        mod = fm.get(p, hps[p][k])
                        P = np.full((len(te), N), np.nan, dtype=np.float32)
                        for a, s in enumerate(te):
                            z = Zte[a]
                            avail = ~np.isnan(z)
                            if sel == "greedyA_avail":      # greedy A-optimal design restricted to this model's own evaluated, non-target benchmarks
                                if (a, k) not in jcache:
                                    f = fm.fa[hps["fa"][k] if "fa" in hps else min(3, N // 2)]
                                    if ("cov", k) not in cache_order: cache_order[("cov", k)] = fa_cov(f)
                                    jcache[(a, k)] = [int(idx[j]) for j in greedy_A(cache_order[("cov", k)][np.ix_(idx, idx)], k, avail=avail[idx])]
                                J = jcache[(a, k)]
                            else:
                                J = [c for c in order if avail[c] and not (fixed_tgt and is_tgt[c])][:k]
                            tgt = np.setdiff1d(np.where(avail & is_tgt)[0], J)
                            if len(J) < k or len(tgt) == 0: continue
                            pr = mod.predict(np.array(J), z[J]) * sd + mu
                            P[a, tgt] = pr[tgt]
                            tr_ = X[s]
                            e = pr[tgt] - tr_[tgt]
                            zs = (pr[tgt] - tr_[tgt]) / sd[tgt]
                            rows.append((fi, int(s), sel, draw, p, k, len(tgt), float((e ** 2).sum()), float(np.abs(e).sum()),
                                         float((zs ** 2).sum()), float(np.abs(zs).sum()), str(hps[p][k]), rank_corr((pr[tgt] - mu[tgt]) / sd[tgt], (tr_[tgt] - mu[tgt]) / sd[tgt])))
                        _put(pred_store, (sel, draw, p, k), te, P, M, N)
        # floor: leave-one-benchmark-out with all other observed benchmarks (per-model, per-target)
        for p in ("fa", "gauss", "ridge", "knn", "pcaridge"):
            if p not in preds: continue
            mod = fm.get(p, hps[p][ks[-1]])
            P = np.full((len(te), N), np.nan, dtype=np.float32)
            for a, s in enumerate(te):
                z = Zte[a]; obs = np.where(~np.isnan(z))[0]
                for c in obs[is_tgt[obs]]:
                    J = obs[obs != c]
                    pr = mod.predict(J, z[J]) * sd + mu
                    P[a, c] = pr[c]
                tg = obs[is_tgt[obs]]
                e = P[a, tg] - X[s][tg]; zs = e / sd[tg]
                rows.append((fi, int(s), "LOBO", 0, p, -1, len(tg), float((e ** 2).sum()), float(np.abs(e).sum()),
                             float((zs ** 2).sum()), float(np.abs(zs).sum()), str(hps[p][ks[-1]]), rank_corr((P[a, tg] - mu[tg]) / sd[tg], (X[s][tg] - mu[tg]) / sd[tg])))
            _put(pred_store, ("LOBO", 0, p, -1), te, P, M, N)
        log(f"[{ds['name']}/{scheme}] fold {fi+1}/{len(folds)} done in {time.time()-t0:.0f}s")
    df = pd.DataFrame(rows, columns=["fold", "model_idx", "sel", "draw", "pred", "k", "n_tgt", "sse", "sae", "sse_std", "sae_std", "hp", "rho_model"])
    df["dataset"] = ds["name"]; df["scheme"] = scheme + ("" if target_frac is None else f"+tgt{target_frac}") + ("" if target_type is None else f"+type_{target_type}") + ("" if max_train is None else f"+M{max_train}") + ("" if not hist_mask else f"+hist{hist_mask:g}"); df["seed"] = seed
    return df, pred_store
