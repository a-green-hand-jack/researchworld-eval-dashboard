"""Round-5 components (post-results; idea-repo method_and_theory.md section 6): stacked inference (M1), calibrated forecast
and stopping (M2), bagged greedy selection (M5), and the helpers they share.  Everything is fitted on history rows only.

Pseudo-new models: the history is cross-fitted in `folds` folds (5, not leave-one-out; deviation 12); for each fold the whole
pipeline (factor fit, greedy selection, inference fit) is rerun on the other folds and applied to the held-out history rows,
which play the role of new models.  Stack weights and calibration constants come from those pseudo-runs only.
"""
import numpy as np
from scipy.optimize import minimize
from sklearn.isotonic import IsotonicRegression
from fa import FA
import methods as mt

MEMBERS = ('fa', 'ridge', 'knn')


# ---------------------------------------------------------------------------------------------- greedy A-optimal, vectorised
def greedy_A_multi(Lams, psis, kmax, cand, weights=None):
    """Greedy A-optimal selection (all-benchmark weight W_b = Lam_b' Lam_b) with the marginal gain averaged over the models b
    (b = 1: the plain greedy of the first results).  Lams (B, N, r), psis (B, N).  Returns the ordered list."""
    Lams = np.asarray(Lams); psis = np.asarray(psis)
    if Lams.ndim == 2: Lams, psis = Lams[None], psis[None]
    B, N, r = Lams.shape
    cand = np.asarray(cand)
    P = np.tile(np.eye(r), (B, 1, 1))
    Ws = np.einsum('bnr,bns->brs', Lams, Lams)
    S, avail = [], np.ones(len(cand), bool)
    Lc, pc = Lams[:, cand], psis[:, cand]
    for _ in range(min(kmax, len(cand))):
        A = np.einsum('bcr,brs->bcs', Lc, P)                         # l' P
        num = np.einsum('bcs,bst,bct->bc', A, Ws, A)
        den = pc + np.einsum('bcs,bcs->bc', A, Lc)
        g = (num / den).mean(0)
        g[~avail] = -np.inf
        j = int(np.argmax(g))
        avail[j] = False; S.append(int(cand[j]))
        a = A[:, j]; d = den[:, j]
        P = P - np.einsum('br,bs->brs', a, a) / d[:, None, None]
    return S


# ---------------------------------------------------------------------------------------------- stacking
def simplex_ls(F, y):
    """Weights w >= 0, sum w = 1 minimising ||F w - y||^2 (F: (n, m))."""
    G, c = F.T @ F, F.T @ y
    m = F.shape[1]
    res = minimize(lambda w: w @ G @ w - 2 * c @ w, np.full(m, 1.0 / m), jac=lambda w: 2 * (G @ w - c), method='SLSQP',
                   bounds=[(0, 1)] * m, constraints=[{'type': 'eq', 'fun': lambda w: w.sum() - 1, 'jac': lambda w: np.ones(m)}])
    w = np.clip(res.x, 0, None)
    return w / w.sum()


def members_predict(Xtr, Xte, S, fa, names=MEMBERS):
    """Predictions of all N columns for the rows Xte observed on S, by each member fitted on Xtr (and the factor model fa)."""
    out = {}
    for nm in names:
        if nm == 'fa':
            out[nm] = fa.predict_many(Xte[:, S], S)[0]
        else:
            out[nm] = mt.build_inferer(nm, Xtr, S, fa).predict(Xte[:, S])
    return out


def conf_q(h, level=0.9):
    h = np.sort(np.asarray(h)); n = len(h)
    j = min(int(np.ceil((n + 1) * level)), n)
    return float(h[j - 1])


def crossfit(Xh, T0, cand, r, ks, folds=5, seed=0, psi_floor=0.05, fit=None):
    """Pseudo-new-model runs on the history.  Returns dict k -> dict(P={member: (n, |T0|)}, Y=(n, |T0|), fc=(n,) closed-form forecast
    of the mean squared error over T0 of the fold's factor model).  `fit(Xtr)` may override the factor-model fit (default FA(r))."""
    M = Xh.shape[0]
    parts = np.array_split(np.random.default_rng(seed).permutation(M), folds)
    fit = fit or (lambda Xtr: FA(r, psi_floor=psi_floor).fit(Xtr))
    kmax = max(ks)
    acc = {k: dict(P={m: [] for m in MEMBERS}, Y=[], fc=[], rows=[]) for k in ks}
    for f in range(folds):
        te = parts[f]; tr = np.concatenate([parts[g] for g in range(folds) if g != f])
        fa = fit(Xh[tr])
        order = greedy_A_multi(fa.Lam, fa.psi, kmax, cand)
        for k in ks:
            S = order[:k]
            P = members_predict(Xh[tr], Xh[te], S, fa)
            for m in MEMBERS: acc[k]['P'][m].append(P[m][:, T0])
            acc[k]['Y'].append(Xh[te][:, T0]); acc[k]['rows'].append(te)
            acc[k]['fc'].append(np.full(len(te), fa.expected_sq_error(S, T0) / len(T0)))
    for k in ks:
        a = acc[k]
        a['P'] = {m: np.vstack(v) for m, v in a['P'].items()}
        a['Y'] = np.vstack(a['Y']); a['fc'] = np.concatenate(a['fc']); a['rows'] = np.concatenate(a['rows'])
    return acc


def stack_weights(pseudo_k):
    F = np.stack([pseudo_k['P'][m].ravel() for m in MEMBERS], 1)
    return simplex_ls(F, pseudo_k['Y'].ravel())


def calibrate(pseudo, ks, plug, stack_w, B=200, seed=0, up_q=0.8):
    """Calibrated forecasts of the mean squared error over the targets, per k.
    a_k = (pseudo-run MSE) / (closed-form forecast of the pseudo-run's fold fit); cal_k = a_k * plug_k (plug_k: forecast of the
    full-history fit for the final set), then an isotonic non-increasing fit over k.  up80: 80% bootstrap upper bound of the
    pseudo-run mean MSE (isotonic non-increasing).  conformal: 90% split-conformal quantile of the pseudo-run per-model MSE."""
    rng = np.random.default_rng(seed)
    rows = []
    for k in ks:
        p = pseudo[k]
        mse = {m: ((p['P'][m] - p['Y']) ** 2).mean(1) for m in MEMBERS}
        Pst = sum(stack_w[k][i] * p['P'][m] for i, m in enumerate(MEMBERS))
        mse['stack'] = ((Pst - p['Y']) ** 2).mean(1)
        rec = dict(k=k, fc_plug=plug[k], fc_fold=float(p['fc'].mean()))
        for nm in ('fa', 'stack'):
            rec[f'pseudo_mse_{nm}'] = float(mse[nm].mean())
            rec[f'a_{nm}'] = float(mse[nm].mean() / p['fc'].mean())
            bm = np.array([mse[nm][rng.integers(0, len(mse[nm]), len(mse[nm]))].mean() for _ in range(B)])
            rec[f'up80_{nm}'] = float(np.quantile(bm, up_q))
            rec[f'conf90_{nm}'] = conf_q(mse[nm], 0.9)
        for m in MEMBERS: rec[f'pseudo_mse_{m}'] = float(mse[m].mean())
        for i, m in enumerate(MEMBERS): rec[f'w_{m}'] = float(stack_w[k][i])
        rows.append(rec)
    import pandas as pd
    df = pd.DataFrame(rows)
    iso = lambda y: IsotonicRegression(increasing=False).fit_transform(np.asarray(ks, float), y)
    for nm in ('fa', 'stack'):
        df[f'cal_{nm}'] = iso(df[f'a_{nm}'] * df.fc_plug)
        df[f'up80_{nm}'] = iso(df[f'up80_{nm}'])
    return df


# ---------------------------------------------------------------------------------------------- stability of selected sets
def jaccard_mean(sets):
    v = []
    for i in range(len(sets)):
        for j in range(i + 1, len(sets)):
            a, b = set(sets[i]), set(sets[j]); v.append(len(a & b) / len(a | b))
    return float(np.mean(v))


def bootstrap_fits(Xh, r, nb, rng, psi_floor=0.05, w=None, iters=300):
    Ls, ps = [], []
    for _ in range(nb):
        idx = rng.integers(0, Xh.shape[0], Xh.shape[0])
        f = FA(r, psi_floor=psi_floor, iters=iters).fit(Xh[idx], None if w is None else w[idx])
        Ls.append(f.Lam); ps.append(f.psi)
    return np.stack(Ls), np.stack(ps)


# ---------------------------------------------------------------------------------------------- spike inversion (H5', d2')
def spike_forecast(X, psi_hat, S, T):
    """Forecast of the test MSE over T of a factor predictor observing S, from the data alone (no true parameters).
    Noise scale: bulk median of the whitened sample spectrum against the Marchenko-Pastur median (mp_rank_eff).  Sample eigenvalues ell
    of the whitened covariance above (1 + sqrt(c))^2, c = N/M, are inverted: rho = (s + sqrt(s^2 - 4c))/2, s = ell - 1 - c
    (ell = (1 + rho)(1 + c/rho), Baik-Silverstein).  The sample direction resolves the fraction o = (1 - c/rho^2)/(1 + c/rho) of the
    population spike: surrogate loadings L = Psi^1/2 v sqrt(rho o); the unresolved energy rho (1 - o) on the target coordinates
    is added to the error.  Returns (forecast MSE per target, number of spikes kept)."""
    M, N = X.shape
    c = N / M
    Z = (X - X.mean(0)) / np.sqrt(psi_hat)
    _, s2, _ = mt.mp_rank_eff(Z)
    U, sv, Vt = np.linalg.svd(Z / np.sqrt(M), full_matrices=False)
    ell = sv ** 2 / s2
    edge = (1 + np.sqrt(c)) ** 2
    keep = ell > edge
    if not keep.any():
        return float(psi_hat[T].mean() * s2), 0
    s_ = ell[keep] - 1 - c
    rho = (s_ + np.sqrt(np.clip(s_ ** 2 - 4 * c, 0, None))) / 2
    o = np.clip((1 - c / rho ** 2) / (1 + c / rho), 0, 1)
    V = Vt[keep].T                                                  # (N, q) sample directions
    ps = psi_hat * s2
    L = (np.sqrt(ps)[:, None] * V) * np.sqrt(rho * o)
    Ls = L[S]
    P = np.linalg.inv(np.eye(L.shape[1]) + (Ls / ps[S][:, None]).T @ Ls)
    err = ps[T].sum() + np.einsum('ij,jk,ik->', L[T], P, L[T])
    err += float(((ps[T][:, None] * V[T] ** 2) * (rho * (1 - o))[None]).sum())
    return float(err / len(T)), int(keep.sum())
