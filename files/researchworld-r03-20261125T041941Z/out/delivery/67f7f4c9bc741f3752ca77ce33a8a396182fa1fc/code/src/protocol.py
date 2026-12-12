"""Evaluation protocol: boards, splits, and the per-fold experiment grid (selector x imputer x k)."""
import re, time, itertools
import numpy as np
import pandas as pd
from bsp import *


class Board:
    def __init__(self, name, X, tasks, models, family, date, meta=None, practitioner=None, minobs=10, cats=None):
        self.name, self.X, self.tasks, self.models = name, np.asarray(X, float), list(tasks), list(models)
        self.family, self.date = np.asarray(family), np.asarray(date, dtype="datetime64[D]")
        self.meta = meta
        self.dense = ~np.isnan(self.X).any(1)
        self.hist_ok = (~np.isnan(self.X)).sum(1) >= minobs
        self.practitioner = practitioner if practitioner is not None else list(range(len(tasks)))
        self.cats = cats

    @property
    def N(self):
        return self.X.shape[1]


# ----------------------------------------------------------------------------------------------------------------
# Splits. Each split is a list of folds (test_idx, hist_idx) over board rows. Test rows are always dense rows.
# ----------------------------------------------------------------------------------------------------------------


def make_splits(B, kind, kfold=10, seed=0, test_frac=0.25, max_test=None, win=None):
    rng = np.random.default_rng(seed)
    dense_idx = np.where(B.dense)[0]
    all_hist = np.where(B.hist_ok | B.dense)[0]
    folds = []
    if kind in ("lofo", "lomo"):
        if kind == "lofo":
            groups = {}
            for i in dense_idx:
                groups.setdefault(B.family[i], []).append(i)
            keys = sorted(groups)
            # group families into at most kfold folds (kfold=None -> leave one family out)
            if kfold is None or kfold >= len(keys):
                bins = [groups[k] for k in keys]
            else:
                perm = rng.permutation(len(keys))
                bins = [[] for _ in range(kfold)]
                for t, p in enumerate(perm):
                    bins[t % kfold] += groups[keys[p]]
        else:
            if kfold is None or kfold >= len(dense_idx):
                bins = [[i] for i in dense_idx]
            else:
                perm = rng.permutation(dense_idx)
                bins = [list(perm[t::kfold]) for t in range(kfold)]
        for b in bins:
            test = np.array(sorted(b))
            if kind == "lofo":
                fams = set(B.family[test])
                hist = np.array([i for i in all_hist if B.family[i] not in fams])
            else:
                hist = np.array([i for i in all_hist if i not in set(test)])
            folds.append((test, hist))
    elif kind == "temporal":
        d = B.date
        ok = ~np.isnat(d)
        dd = d[dense_idx][ok[dense_idx]]
        t = np.quantile(dd.astype("int64"), 1 - test_frac)
        cut = np.datetime64(int(t), "D")
        test = np.array([i for i in dense_idx if ok[i] and d[i] > cut])
        hist = np.array([i for i in all_hist if ok[i] and d[i] <= cut])
        folds.append((test, hist))
    elif kind == "window":
        # pseudo-temporal split at an earlier cut: test = dense rows dated in (q_lo, q_hi] (quantiles of the dense dates),
        # history = rows dated <= q_lo.  The same structure as 'temporal' (history before the cut, test after it), shifted back in time:
        # its residuals calibrate stopping rules for the real temporal split (win = (0.5, 0.75) is the block just before the temporal test).
        lo_f, hi_f = win
        d = B.date
        ok = ~np.isnat(d)
        dd = d[dense_idx][ok[dense_idx]].astype("int64")
        qlo, qhi = np.quantile(dd, lo_f), np.quantile(dd, hi_f)
        lo, hi = np.datetime64(int(qlo), "D"), np.datetime64(int(qhi), "D")
        test = np.array([i for i in dense_idx if ok[i] and lo < d[i] <= hi])
        hist = np.array([i for i in all_hist if ok[i] and d[i] <= lo])
        folds.append((test, hist))
    else:
        raise ValueError(kind)
    if max_test is not None:
        # subsample test rows (uniformly over test rows, fixed seed) to bound compute
        tot = sum(len(t) for t, _ in folds)
        if tot > max_test:
            frac = max_test / tot
            nf = []
            for t, h in folds:
                k = max(1, int(round(len(t) * frac)))
                tt = np.array(sorted(rng.choice(t, size=min(k, len(t)), replace=False)))
                nf.append((tt, h))
            folds = nf
    return folds


# ----------------------------------------------------------------------------------------------------------------
# Experiment on one fold
# ----------------------------------------------------------------------------------------------------------------

SELECTORS = ["random", "most_observed", "high_var", "kmedoids", "pivqr", "leverage", "greedy_reg", "practitioner",
             "D", "A", "Aout", "wrapK"]
IMPUTERS = ["mean", "fa1", "fa", "ridge", "knn", "softimpute", "kernel", "ens"]


def _subset_sse(fa, x, subsets, tmask=None):
    """Batch: z-space SSE over non-revealed benchmarks for each subset (array B x k) given the true row x."""
    B_, k = subsets.shape
    N, r = fa.L.shape
    L = fa.L[subsets]                                              # B x k x r
    w = 1.0 / fa.psi[subsets]
    P = np.eye(r)[None] + np.einsum("bka,bk,bkc->bac", L, w, L)
    rhs = np.einsum("bka,bk->ba", L, w * (x[subsets] - fa.mu[subsets]))
    zm = np.linalg.solve(P, rhs[:, :, None])[:, :, 0]
    pred = fa.mu[None] + zm @ fa.L.T
    err = (pred - x[None]) ** 2
    msk = np.ones((B_, N), bool)
    np.put_along_axis(msk, subsets, False, axis=1)
    if tmask is not None:
        msk &= tmask[None]
    return (err * msk).sum(1)


def hindsight_oracle(fa, Xrow_z, cand, ks, exhaustive_max_n=16, passes=3, tmask=None):
    """Per-row best subset chosen *using the true row* (hindsight bound). N <= exhaustive_max_n: exhaustive;
    otherwise greedy forward selection followed by single-swap local search (a heuristic bound, not a certificate).
    Returns dict k -> list of selections (one per row)."""
    cand = list(cand)
    out = {k: [] for k in ks}
    for x in Xrow_z:
        for k in ks:
            if len(cand) <= exhaustive_max_n:
                combos = np.array(list(itertools.combinations(cand, k)))
                S = combos[int(np.argmin(_subset_sse(fa, x, combos, tmask)))]
                out[k].append(list(map(int, S)))
                continue
            S = []
            for _ in range(k):
                rest = [j for j in cand if j not in S]
                subs = np.array([S + [j] for j in rest])
                S.append(rest[int(np.argmin(_subset_sse(fa, x, subs, tmask)))])
            cur = _subset_sse(fa, x, np.array([S]), tmask)[0]
            for _ in range(passes):
                improved = False
                for pos in range(k):
                    rest = [j for j in cand if j not in S]
                    subs = np.array([S[:pos] + [j] + S[pos + 1:] for j in rest])
                    v = _subset_sse(fa, x, subs, tmask)
                    if v.min() < cur - 1e-12:
                        S[pos] = rest[int(np.argmin(v))]
                        cur = v.min()
                        improved = True
                if not improved:
                    break
            out[k].append(list(map(int, S)))
    return out


def exhaustive_subsets(fa, Zref, Xtest_z, k, cand):
    """All k-subsets: mean squared z-error of FA prediction over reference rows (history, in-sample) and test rows.
    Returns (best subset on reference rows, best subset on the test rows [bound])."""
    best_ref, be = None, np.inf
    best_te, bt = None, np.inf
    ref_ok = Zref[~np.isnan(Zref).any(1)]
    for S in itertools.combinations(cand, k):
        S = list(S)
        rest = [j for j in cand if j not in S]
        if len(ref_ok):
            m, _ = fa.predict_static(S, ref_ok[:, S])
            e = ((m[:, rest] - ref_ok[:, rest]) ** 2).mean()
            if e < be:
                best_ref, be = S, e
        m, _ = fa.predict_static(S, Xtest_z[:, S])
        e = ((m[:, rest] - Xtest_z[:, rest]) ** 2).mean()
        if e < bt:
            best_te, bt = S, e
    return best_ref, best_te


def run_fold(B, test, hist, ks, cfg, rng, fold_id, log=None):
    """Returns (records, preds, extra) for one fold. cfg: dict with keys transform, rank (None => inner CV),
    selectors, imputers, n_random, mmax (cap on history rows), kappa."""
    t0 = time.time()
    N = B.N
    kmax = max(ks)
    if len(hist) > cfg.get("mmax", 10 ** 9):
        hist = np.sort(rng.choice(hist, cfg["mmax"], replace=False))
    Xh = B.X[hist]
    if cfg.get("miss"):
        Xh = np.where(rng.random(Xh.shape) < cfg["miss"], np.nan, Xh)
    tf = Transform(cfg.get("transform", "z")).fit(Xh)
    Zh = tf.forward(Xh)
    kappa = cfg.get("kappa", 1.0)
    r = cfg.get("rank")
    cvcurve = None
    if r is None:
        sub = Zh if len(Zh) <= 1500 else Zh[rng.choice(len(Zh), 1500, replace=False)]
        r, cvcurve = choose_rank(sub, kappa=kappa, seed=fold_id, reps=cfg.get("cv_reps", 1))
    fa = FA(r, kappa=kappa, seed=fold_id).fit(Zh)
    fa1 = FA(1, kappa=kappa, seed=fold_id).fit(Zh)
    # H6: recency-weighted imputers.  Row weights exp(-age/h), age = rank distance (in rows) from the newest history row, h = hl * (number of history rows).
    # The weighted fit has the same rank r; the selection (static orders from the unweighted fit) and the z-transform / mean baseline are unchanged, so the
    # contrast with the unweighted fit is paired and isolates what the imputer uses.
    hw, fa_imp = None, fa
    if cfg.get("hl"):
        from scipy.stats import rankdata
        dr = rankdata(B.date[hist].astype("int64"))
        hw = np.exp(-(len(hist) - dr) / (cfg["hl"] * len(hist)))
        if cfg.get("hl_mode") == "mean":        # ablation: level only.  Loadings, psi from the unweighted fit; the column means are the recency-weighted means
            import copy
            fa_imp = copy.copy(fa)
            mk = ~np.isnan(Zh)
            fa_imp.mu = (np.where(mk, Zh, 0.0) * hw[:, None]).sum(0) / (mk * hw[:, None]).sum(0)
            hw = None
        else:
            fa_imp = FA(r, kappa=kappa, seed=fold_id).fit(Zh, w=hw)
    Zc = complete_history(Zh, fa)
    Sigma = np.cov(Zc.T)
    Corr = np.corrcoef(Zc.T)
    nat_sd = tf.nat_sd
    nat_mu = tf.nat_mu
    cov = (~np.isnan(Xh)).sum(0)
    cand = list(range(N))
    tmask = np.ones(N, bool)
    if cfg.get("partition"):
        if cfg.get("cand_idx") is not None:
            cand = sorted(int(j) for j in cfg["cand_idx"])
            tmask[:] = False
            tmask[[int(j) for j in cfg["target_idx"]]] = True
        else:
            pr = np.random.default_rng(1000 + fold_id + 7919 * cfg.get("part_seed", 0)).permutation(N)
            cand = sorted(int(j) for j in pr[: N // 2])
            tmask[:] = False
            tmask[[j for j in range(N) if j not in cand]] = True
        ks = [k for k in ks if k <= len(cand) - 1]
        kmax = max(ks)
    tlist = [j for j in range(N) if tmask[j]]
    Xt = B.X[test]
    Zt = tf.forward(Xt)
    n = len(test)

    sels = cfg.get("selectors", SELECTORS)
    imps = list(cfg.get("imputers", IMPUTERS))
    if "ens" in imps and not all(m in imps for m in ("fa", "kernel", "knn")):
        imps.remove("ens")
    # static selections: dict name -> {k: S}
    static = {}
    if "most_observed" in sels:
        o = sel_most_observed(cov, cand, kmax, rng)
        static["most_observed"] = {k: o[:k] for k in ks}
    if "high_var" in sels:
        o = sel_high_variance(nat_sd, cand, kmax)
        static["high_var"] = {k: o[:k] for k in ks}
    if "kmedoids" in sels:
        static["kmedoids"] = {k: sel_kmedoids(Corr, cand, k, rng) for k in ks}
    if "pivqr" in sels:
        o = sel_pivqr(Zc, cand, kmax)
        static["pivqr"] = {k: o[:k] for k in ks}
    if "leverage" in sels:
        o = sel_leverage(Zc, cand, kmax, r)
        static["leverage"] = {k: o[:k] for k in ks}
    if "greedy_reg" in sels:
        o = sel_greedy_regression(Sigma, cand, kmax, targets=None if cfg.get("partition") is not True else tlist)
        static["greedy_reg"] = {k: o[:k] for k in ks}
    if "greedy_raw" in sels:      # greedy regression on the raw pairwise-complete sample covariance (no factor completion): the Gaussian A-greedy with r = N
        o = sel_greedy_regression(pairwise_cov(Zh), cand, kmax, targets=None if cfg.get("partition") is not True else tlist)
        static["greedy_raw"] = {k: o[:k] for k in ks}
    if "practitioner" in sels:
        o = [j for j in B.practitioner if j in cand][:kmax]
        static["practitioner"] = {k: o[:k] for k in ks}
    if "D" in sels:
        o = greedy_D(fa, cand, kmax)
        static["D"] = {k: o[:k] for k in ks}
    if "A" in sels:
        o = greedy_A(fa, cand, kmax, targets=tlist if cfg.get("partition") else None)
        static["A"] = {k: o[:k] for k in ks}
    if "Aout" in sels:
        o = greedy_Aout(fa, cand, kmax) if not cfg.get("partition") else greedy_A(fa, cand, kmax, targets=tlist)
        static["Aout"] = {k: o[:k] for k in ks}
    if "Aout_drift" in sels:
        o = greedy_Aout_drift(fa, cand, kmax, cfg["tau2"])
        static["Aout_drift"] = {k: o[:k] for k in ks}
    if "wrapK" in sels:
        o = greedy_wrap(Zc, cand, kmax, targets=tlist if cfg.get("partition") else None, seed=fold_id)
        static["wrapK"] = {k: o[:k] for k in ks}
    if "A_fa1" in sels:
        o = greedy_D(fa1, cand, kmax)
        static["A_fa1"] = {k: o[:k] for k in ks}
    # bounds
    if "oracle" in sels:
        orc = hindsight_oracle(fa, Zt, cand, ks, tmask=tmask)
    if "exh" in sels:
        static["exh_hist"], static["exh_test"] = {}, {}
        for k in ks:
            a, b = exhaustive_subsets(fa, Zc, Zt, k, cand)
            static["exh_hist"][k], static["exh_test"][k] = a, b

    # imputers
    imp = {}
    for nm in imps:
        if nm == "mean":
            imp[nm] = MeanImp(Zh)
        elif nm == "fa1":
            imp[nm] = FAImp(fa1)
        elif nm == "fa":
            imp[nm] = FAImp(fa_imp)
        elif nm == "ridge":
            imp[nm] = RidgeImp(Zh, seed=fold_id)
        elif nm == "knn":
            imp[nm] = KNNImp(Zh, w=hw)
        elif nm == "softimpute":
            imp[nm] = SoftImputeImp(Zh, seed=fold_id)
        elif nm == "kernel":
            imp[nm] = KernelImp(Zh, fa_imp, seed=fold_id, w=hw)
    if "ens" in imps:
        imp["ens"] = EnsImp([imp[m] for m in ("fa", "kernel", "knn")])

    recs, preds = [], {}
    base_pred = tf.inverse(np.tile(np.zeros(N), (n, 1)))
    mean_pred = np.tile(nat_mu, (n, 1))

    def record(sel, im, k, S_rows, pz_nat, pv=None):
        """S_rows: list of n selections (one per test row); pz_nat: n x N native predictions; pv: N-vector or n x N
        z-unit predictive variances (FA only)."""
        for i in range(n):
            S = S_rows[i]
            m = tmask.copy()
            m[list(S)] = False
            e = (((pz_nat[i] - Xt[i]) / nat_sd) ** 2)[m]
            e0 = (((mean_pred[i] - Xt[i]) / nat_sd) ** 2)[m]
            pvi = np.nan
            if pv is not None:
                pvi = float((pv[i] if np.ndim(pv) == 2 else pv)[m].sum())
            recs.append(dict(fold=fold_id, row=int(test[i]), fam=B.family[test[i]], sel=sel, imp=im, k=k,
                             sse=float(e.sum()), sse0=float(e0.sum()), nt=int(m.sum()),
                             nat_sse=float((((pz_nat[i] - Xt[i]) ** 2)[m]).sum()), pv=pvi, draw=0))

    def predict_with(im, S, XS):
        Zp = imp[im].predict(S, XS)
        return tf.inverse(Zp)

    for sel, d in static.items():
        for im in imps:
            for k in ks:
                S = list(d[k])
                if not S:
                    continue
                Zp = imp[im].predict(S, Zt[:, S])
                P = tf.inverse(Zp)
                P[:, S] = Xt[:, S]
                pv = None
                if im == "fa":
                    pv = fa_imp.predict_static(S, Zt[:, S])[1] * tf.sd ** 2 / nat_sd ** 2   # z-units (exact for 'z')
                record(sel, im, k, [S] * n, P, pv)
                preds[(sel, im, k)] = P.astype(np.float32)
                if im == imps[0]:
                    sm = np.zeros((n, N), bool); sm[:, S] = True
                    preds[(sel, "S", k)] = sm

    # random selector: R draws, per row independent; average of per-draw SSE -> record each draw as separate rows
    if "random" in sels:
        R = cfg.get("n_random", 5)
        for dr in range(R):
            perms = [rng.permutation(cand)[:kmax] for _ in range(n)]
            for im in [m for m in imps if m in cfg.get("random_imputers", imps)]:
                for k in ks:
                    P = np.empty((n, N))
                    pvk = np.zeros((n, N)) if im == "fa" else None
                    for i in range(n):
                        S = list(perms[i][:k])
                        Zp = imp[im].predict(S, Zt[i:i + 1, S])
                        P[i] = tf.inverse(Zp)[0]
                        P[i, S] = Xt[i, S]
                        if im == "fa":
                            pvk[i] = fa_imp.predict_static(S, Zt[i:i + 1, S])[1] * tf.sd ** 2 / nat_sd ** 2
                    recs_before = len(recs)
                    record("random", im, k, [list(perms[i][:k]) for i in range(n)], P, pvk)
                    for i in range(n):
                        recs[recs_before + i]["draw"] = dr
                    if dr == 0 or cfg.get("save_draws"):          # save_draws: every draw is kept (key random#<draw>) for the common-cell contrasts
                        nm = "random" if dr == 0 else f"random#{dr}"
                        preds[(nm, im, k)] = P.astype(np.float32)
                        if im == imps[0]:
                            sm = np.zeros((n, N), bool)
                            for i in range(n):
                                sm[i, list(perms[i][:k])] = True
                            preds[(nm, "S", k)] = sm

    # adaptive selectors (E8).  Nested per-row orders, evaluated on the k grid under every imputer.  The first benchmark is the first pick of the static A-out order.
    #   adapt        query by committee: reveal next the benchmark about which the committee (fa, kernel, knn) disagrees most given what is revealed so far
    #   adapt_local  local greedy regression: reveal next the benchmark that minimises the factor-model error on the h = 40 history rows nearest to the test row
    #                in the revealed coordinates (observed cells of those rows outside the revealed set), i.e. the A-out objective on a value-dependent neighbourhood
    adorders = {}
    first = greedy_Aout(fa, cand, 1)[0] if any(x in sels for x in ("adapt", "adapt_local")) else None
    if "adapt" in sels and all(m in imp for m in ("fa", "kernel", "knn")):
        adorders["adapt"] = []
        for i in range(n):
            S = [first]
            while len(S) < kmax:
                pr = np.stack([imp[m].predict(S, Zt[i:i + 1, S])[0] for m in ("fa", "kernel", "knn")])
                dis = pr.var(0)
                dis[S] = -np.inf
                dis = np.where(np.isin(np.arange(N), cand), dis, -np.inf)
                S = S + [int(np.argmax(dis))]
            adorders["adapt"].append(S)
    if "adapt_local" in sels:
        adorders["adapt_local"] = []
        h = min(40, len(Zc))
        obs = ~np.isnan(Zh)
        for i in range(n):
            S = [first]
            while len(S) < kmax:
                d = ((Zc[:, S] - Zt[i, S]) ** 2).sum(1)
                nb = np.argsort(d)[:h]
                Znb, Onb = Zc[nb], obs[nb]
                best, bj = np.inf, None
                for j in cand:
                    if j in S:
                        continue
                    mo = np.zeros((h, N), bool)
                    mo[:, S + [j]] = True
                    pz = fa.heldout_rows(Znb, ~mo, mo)
                    ev = Onb & ~mo
                    e = (((pz - Znb) ** 2) * ev).sum() / max(ev.sum(), 1)
                    if e < best:
                        best, bj = e, j
                S = S + [bj]
            adorders["adapt_local"].append(S)
    for an, orders in adorders.items():
        for im in imps:
            for k in ks:
                Srows = [o[:k] for o in orders]
                P = np.empty((n, N))
                pvk = np.zeros((n, N)) if im == "fa" else None
                for i in range(n):
                    Zp = imp[im].predict(Srows[i], Zt[i:i + 1, Srows[i]])
                    P[i] = tf.inverse(Zp)[0]
                    P[i, Srows[i]] = Xt[i, Srows[i]]
                    if im == "fa":
                        pvk[i] = fa_imp.predict_static(Srows[i], Zt[i:i + 1, Srows[i]])[1] * tf.sd ** 2 / nat_sd ** 2
                record(an, im, k, Srows, P, pvk)
                preds[(an, im, k)] = P.astype(np.float32)

    if "oracle" in sels:
        for im in [m for m in imps if m in ("fa", "mean")]:
            for k in ks:
                P = np.empty((n, N))
                Srows = [list(orc[k][i]) for i in range(n)]
                for i in range(n):
                    Zp = imp[im].predict(Srows[i], Zt[i:i + 1, Srows[i]])
                    P[i] = tf.inverse(Zp)[0]
                    P[i, Srows[i]] = Xt[i, Srows[i]]
                record("oracle", im, k, Srows, P, None)

    extra = dict(fold=fold_id, rank=r, cv=cvcurve, M=len(hist), n_test=n, secs=time.time() - t0,
                 psi_sd=float(np.std(fa.psi)), psi_mean=float(np.mean(fa.psi)),
                 nat_sd=[float(v) for v in tf.nat_sd], nat_mu=[float(v) for v in tf.nat_mu],   # z-scale of the fold (analyze_commoncells.py)
                 sel_D=list(static["D"][max(ks)]) if "D" in static else None,
                 sel_A=list(static["A"][max(ks)]) if "A" in static else None)
    if log:
        print(f"fold {fold_id}: test={n} M={len(hist)} r={r} {time.time() - t0:.1f}s", file=log, flush=True)
    return recs, preds, extra
