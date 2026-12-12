"""Nested, leakage-free cold-start protocol on a dense score matrix.

For each repetition ("split") the N benchmarks are partitioned into a candidate pool P and a FIXED
target set T (|T| ~ tfrac*N). For each held-out group of models (family / single model), the
standardiser, effective rank, factor model and every selector are fitted on the training models only;
the held-out models' scores on P are then revealed only for the selected S (|S|=k) and every method is
scored on the same T. Per-case outputs (model x split x selector x imputer x k) are returned.
"""
import numpy as np, pandas as pd
from scipy.stats import rankdata
import core

KGRID_BASE = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 48]
SEL_RANDOM = {"random", "strat"}


def kgrid(nP):
    return [k for k in KGRID_BASE if k < nP] + [nP]


def make_splits(N, n_splits, tfrac, seed, cats=None, mode="random"):
    """List of (P, T). mode 'random': random 30% of the benchmarks as targets. mode 'category':
    targets = all benchmarks of one randomly chosen category group (shift condition)."""
    rng = np.random.default_rng(seed)
    out = []
    nT = max(2, int(round(tfrac * N)))
    for i in range(n_splits):
        if mode == "random":
            perm = rng.permutation(N)
            T, P = np.sort(perm[:nT]), np.sort(perm[nT:])
        else:
            uc = np.unique(cats)
            c = uc[i % len(uc)]
            T = np.where(np.asarray(cats) == c)[0]
            P = np.setdiff1d(np.arange(N), T)
        out.append((P, T))
    return out


def rank_metrics(pred, true):
    """pred: (D, M, nT); true: (M, nT). Per draw: mean over targets of Spearman across models, top-1 hit
    (argmax predicted == argmax true), top-5 hit (true best within the 5 highest predicted)."""
    D, M, nT = pred.shape
    rp = np.apply_along_axis(rankdata, 1, pred)                     # D M nT
    rt = np.apply_along_axis(rankdata, 0, true)                     # M nT
    rp_c, rt_c = rp - rp.mean(1, keepdims=True), rt - rt.mean(0, keepdims=True)
    sp = (rp_c * rt_c).sum(1) / (np.sqrt((rp_c ** 2).sum(1) * (rt_c ** 2).sum(0)) + 1e-12)  # D nT
    best = true.argmax(0)                                           # nT
    top1 = (pred.argmax(1) == best).mean(1)                        # D
    order = np.argsort(-pred, axis=1)[:, :5, :]                    # D 5 nT
    top5 = (order == best[None, None, :]).any(1).mean(1)
    return sp.mean(1), top1, top5


def run_protocol(X, groups, cats, splits, selectors, imputers, seed=0, D_rand=200, D_slow=50, D_rank=20,
                 kmax_wrap=24, keep_pred=True, verbose=False):
    """X: (M, N) raw scores (dense). groups: (M,) held-out group id per model. cats: (N,) category label.
    Returns dict(per_case, rank, theory, fold_info)."""
    M, N = X.shape
    cats = np.asarray(cats)
    ug = np.unique(groups)
    rng_master = np.random.default_rng(seed)
    per_case, rank_rows, theory_rows, fold_rows = [], [], [], []
    # random orders are shared by all folds of a split (paired comparisons)
    for si, (P, T) in enumerate(splits):
        rng = np.random.default_rng([seed, si])
        kg = kgrid(len(P))
        D_all = max(D_rand, 1)
        rand_orders = np.stack([rng.permutation(P) for _ in range(D_all)])
        strat_orders = core.stratified_orders(P, cats, D_all, rng) if "strat" in selectors else None
        preds = {}                       # (sel, imp, k) -> (Dsub, M, nT)
        mse_std_acc, mse_pts_acc = {}, {}
        sdT = None
        for g in ug:
            te = np.where(groups == g)[0]
            tr = np.where(groups != g)[0]
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9
            Ztr, Zte = (X[tr] - mu) / sd, (X[te] - mu) / sd
            r_hat, _ = core.parallel_analysis(Ztr, np.random.default_rng([seed, si, int(te[0])]))
            B, psi = core.fit_fa(Ztr, r_hat)
            _, _, Vt = np.linalg.svd(Ztr, full_matrices=False)
            ctx = dict(B=B, psi=psi, V=Vt[:r_hat].T)
            fold_rows.append(dict(split=si, group=g, r_hat=r_hat, mu_hat=core.coherence(B, psi)[0],
                                  psi_mean=float(psi.mean()), n_train=len(tr)))
            # ---- selector orders (each: (D, |P|-ish) arrays, nested prefixes)
            orders = {}
            for s in selectors:
                if s == "random":
                    orders[s] = rand_orders
                elif s == "strat":
                    orders[s] = strat_orders
                elif s == "reliab":
                    orders[s] = np.array([core.reliability_order(psi, P, len(P))])
                elif s == "pivqr":
                    orders[s] = np.array([core.pivoted_qr_order(Ztr, P, len(P))])
                elif s == "wrapper":
                    kw = min(kmax_wrap, len(P))
                    o = core.wrapper_greedy_order(Ztr, P, T, kw)
                    orders[s] = np.array([o + [j for j in P if j not in o]])    # beyond kmax_wrap: rank-order filler
                elif s == "ours":
                    orders[s] = np.array([core.greedy_variance_order(B, psi, P, T, len(P))])
                elif s == "ours_cv":
                    r_cv = core.select_rank_cv(Ztr, P, T, np.random.default_rng([seed, si, int(te[0]), 7]))
                    B2, psi2 = core.fit_fa(Ztr, r_cv)
                    orders[s] = np.array([core.greedy_variance_order(B2, psi2, P, T, len(P))])
            if "facv" in imputers or "ours_cv" in selectors:
                r_cv = core.select_rank_cv(Ztr, P, T, np.random.default_rng([seed, si, int(te[0]), 7]))
                ctx["B2"], ctx["psi2"] = core.fit_fa(Ztr, r_cv)
                fold_rows[-1]["r_cv"] = r_cv
            Zte_T = Zte[:, T]
            sdT = sd[T]
            evals = [(None, "colmean", 0)] + [(None, i, kg[-1]) for i in imputers if i != "colmean"]
            jobs = []
            for imp in imputers:
                if imp == "colmean":
                    jobs.append(("none", imp, 0, None))
                else:
                    jobs.append(("none", imp, kg[-1], np.array([P])))   # full pool, selector-free
            for s in selectors:
                for k in kg[:-1]:
                    for imp in imputers:
                        if imp == "colmean":
                            continue
                        jobs.append((s, imp, k, orders[s][:, :k]))
            for s, imp, k, S in jobs:
                if S is None:
                    S = np.zeros((1, 0), dtype=int)
                Dn = S.shape[0]
                if s in SEL_RANDOM:
                    Dn = D_rand if imp in core.CHEAP else min(D_slow, D_rand)
                    S = S[:Dn]
                if k == 0:
                    pr = core.imp_colmean(S, Ztr, Zte, T, ctx)
                else:
                    pr = core.IMPUTERS[imp](S, Ztr, Zte, T, ctx)             # D m nT
                err = pr - Zte_T[None]
                mse_std = (err ** 2).mean(-1)                                 # D m
                mse_pts = ((err * sdT) ** 2).mean(-1)
                key = (s, imp, k)
                a = mse_std_acc.setdefault(key, np.full((Dn, M), np.nan))
                b = mse_pts_acc.setdefault(key, np.full((Dn, M), np.nan))
                a[:, te], b[:, te] = mse_std, mse_pts
                if keep_pred:
                    pk = preds.setdefault(key, np.full((min(Dn, D_rank), M, len(T)), np.nan))
                    pk[:, te] = pr[:D_rank] * sdT + mu[T]
                if imp in ("fa", "facv") and k > 0:
                    Bq, psq = (B, psi) if imp == "fa" else (ctx["B2"], ctx["psi2"])
                    if k == len(P):
                        Sd = np.array([P])
                    else:
                        Sd = S
                    t1 = np.mean([(core.t1_excess(Bq, psq, row, T) + psq[T].sum()) / len(T) for row in Sd[:20]])
                    theory_rows.append(dict(split=si, group=g, selector=s, imputer=imp, k=k, t1_std=t1, n_te=len(te)))
        Ttrue = X[:, T]
        for key in mse_std_acc:
            s, imp, k = key
            a, b = mse_std_acc[key], mse_pts_acc[key]
            for m in range(M):
                per_case.append((si, s, imp, k, m, a[:, m].mean(), b[:, m].mean()))
            if s in SEL_RANDOM:
                per_case_draw_sd = float(np.sqrt(b.mean(1)).std())
                rank_rows.append(dict(split=si, selector=s, imputer=imp, k=k, draw_sd_rmse=per_case_draw_sd))
        if keep_pred:
            for key, pk in preds.items():
                s, imp, k = key
                sp, t1_, t5_ = rank_metrics(pk, Ttrue)
                rank_rows.append(dict(split=si, selector=s, imputer=imp, k=k, spearman=sp.mean(), top1=t1_.mean(),
                                      top5=t5_.mean()))
        if verbose:
            print("split", si, "done", flush=True)
    pc = pd.DataFrame(per_case, columns=["split", "selector", "imputer", "k", "model", "mse_std", "mse_pts"])
    return dict(per_case=pc, rank=pd.DataFrame(rank_rows), theory=pd.DataFrame(theory_rows),
                fold_info=pd.DataFrame(fold_rows))
