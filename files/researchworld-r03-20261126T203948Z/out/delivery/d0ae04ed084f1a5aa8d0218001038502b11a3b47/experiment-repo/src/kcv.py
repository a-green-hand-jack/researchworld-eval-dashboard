"""History-only estimate of the error curve E(k) and of k_q, the smallest k that removes a share q of the column-mean error (experiment-repo#7, F2).
Inner family-grouped K-fold on the history, leakage-free (each fold standardises with its own training rows). For each held-out history row and each k, reveal k
random observed columns S, predict the remaining observed columns with a rank-r PPCA fitted on the training folds, record the mean squared error (z units).
k_q = smallest grid k with Ehat(k) <= (1 - q) Ehat(0), Ehat(0) = mean squared z of the column-mean predictor over the same held-out rows (all observed columns);
the target is a share of the prior error, so it needs no floor. Ehat(k) is made non-increasing by isotonic regression before the first-crossing is read.
Rank per k: smallest rank within 1% of the best pooled error on reveal draws A, error then measured on the independent draws B (same fold fits).
Interval: family-cluster bootstrap over the held-out rows' groups; a resample that never reaches the level counts as +inf (a bound in that mass is NaN = not reached).
library: recs = inner_curve(X, groups, ks, seed); R, rank_k = curve_rows(recs); curve, kq, E0 = curve_and_kq(R, ks, qs, B, seed)"""
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
from . import fa

RANKS = [1, 2, 3, 4, 6, 8, 12, 16, 24]
QS = (0.5, 0.6, 0.7, 0.8)


def inner_curve(X, groups, ks, ranks=RANKS, n_folds=5, seed=0, fa_iter=80, n_rep=3, max_rows=0):
    """X: M x N raw scores (NaN missing). Returns records (group, row, k, errors per rank on draws A, on draws B, e0 of the row)."""
    rng = np.random.default_rng(seed)
    M, N = X.shape
    groups = np.asarray(groups)
    fold_of = fa.group_folds(groups, n_folds, seed)
    recs = []
    for f in range(n_folds):
        te = np.where(fold_of == f)[0]; tr = np.where(fold_of != f)[0]
        if len(te) == 0 or len(tr) < 10: continue
        if max_rows and len(te) > max_rows: te = np.sort(rng.choice(te, max_rows, replace=False))
        Z, mask, mu, sd = fa.standardise(X[tr])
        fits = [fa.fit_fa(Z, mask, min(r, N - 2), n_iter=fa_iter) for r in ranks]
        Zt = (X[te] - mu) / sd
        for ii, i in enumerate(te):
            obs = np.where(~np.isnan(X[i]))[0]
            e0 = float((Zt[ii, obs] ** 2).mean())
            for k in ks:
                if len(obs) < k + 3: continue
                eA, eB = [], []
                for lst in (eA, eB):
                    acc = np.zeros(len(ranks))
                    for _ in range(n_rep):
                        S = rng.choice(obs, k, replace=False); Tt = np.setdiff1d(obs, S); zS = Zt[ii, S][None]
                        acc += [((fa.predict_fa(W, psi, S, Tt, zS)[0][0] - Zt[ii, Tt]) ** 2).mean() for W, psi in fits]
                    lst.append(acc / n_rep)
                recs.append((groups[i], i, k, eA[0], eB[0], e0))
    return recs


def curve_rows(recs, ranks=RANKS, tol=1.01):
    df = pd.DataFrame(recs, columns=['group', 'row', 'k', 'eA', 'eB', 'e0'])
    out = []; rank_k = {}
    for k, d in df.groupby('k'):
        A = np.stack(d.eA.values).mean(0)
        j = int(np.argmax(A <= A.min() * tol)); rank_k[int(k)] = ranks[j]
        out.append(pd.DataFrame(dict(group=d.group.values, row=d.row.values, k=int(k), e=[b[j] for b in d.eB.values], e0=d.e0.values)))
    return pd.concat(out, ignore_index=True), rank_k


def first_k(ks, y, thr):
    ok = np.where(np.asarray(y) <= thr)[0]
    return float(ks[ok[0]]) if len(ok) else np.nan


def _iso(ks, y):
    return IsotonicRegression(increasing=False).fit_transform(np.log(ks), y)


def kq_of(ks, curve, E0, qs):
    c = _iso(np.asarray(ks, float), curve)
    return [first_k(ks, c, (1 - q) * E0) for q in qs]


def curve_and_kq(R, ks, qs=QS, B=1000, seed=0):
    """R: per-row errors (group, row, k, e, e0). Returns curve (k, err, lo, hi), k_q table (q, k, lo, hi, frac_not_reached), E0."""
    rng = np.random.default_rng(seed)
    gs = sorted(R.group.unique()); gi = {g: i for i, g in enumerate(gs)}
    ksl = [k for k in ks if (R.k == k).any()]
    S = np.zeros((len(gs), len(ksl))); C = np.zeros_like(S)
    for j, k in enumerate(ksl):
        g = R[R.k == k].groupby('group').agg(e=('e', 'sum'), n=('e', 'size'))
        for name, r in g.iterrows(): S[gi[name], j] = r.e; C[gi[name], j] = r.n
    rr = R.drop_duplicates('row'); g0 = rr.groupby('group').agg(e0=('e0', 'sum'), n=('e0', 'size'))
    S0 = np.zeros(len(gs)); C0 = np.zeros(len(gs))
    for name, r in g0.iterrows(): S0[gi[name]] = r.e0; C0[gi[name]] = r.n
    pt = S.sum(0) / C.sum(0); E0 = S0.sum() / C0.sum()
    idx = rng.integers(0, len(gs), (B, len(gs)))
    bs = np.stack([S[i].sum(0) / np.maximum(C[i].sum(0), 1) for i in idx]); bs0 = np.array([S0[i].sum() / max(C0[i].sum(), 1) for i in idx])
    curve = pd.DataFrame([dict(k=k, err=pt[j], lo=np.percentile(bs[:, j], 2.5), hi=np.percentile(bs[:, j], 97.5)) for j, k in enumerate(ksl)])
    k0 = kq_of(ksl, pt, E0, qs)
    kb = np.array([kq_of(ksl, bs[b], bs0[b], qs) for b in range(B)])
    kq = []
    for a, q in enumerate(qs):
        v = np.where(np.isnan(kb[:, a]), np.inf, kb[:, a])
        lo, hi = float(np.percentile(v, 2.5, method='lower')), float(np.percentile(v, 97.5, method='higher'))
        kq.append(dict(q=q, k=k0[a], lo=lo if np.isfinite(lo) else np.nan, hi=hi if np.isfinite(hi) else np.nan, frac_not_reached=float(np.isnan(kb[:, a]).mean())))
    return curve, pd.DataFrame(kq), float(E0)
