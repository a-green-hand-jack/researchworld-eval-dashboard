"""Reporting protocols. Every protocol returns rows (protocol, estimate, lo, hi, delivered config) for one
replication; the harness scores each row against the fresh accuracy of the config it delivers.

Fixed-selection estimators (Tier A) work from the trace Y (n questions x k evaluated configs, selected column j):
  R0   resubstitution (mean over the whole search set, demos included);   R1  mean over the search set minus the
  demo reservoir (the optimizer's validation split);  R4a optimism bootstrap (question resampling, argmax re-applied);
  R4b empirical-Bayes shrinkage of paired config means;  R4c Gaussian-multiplier simultaneous band (CCK 2013);
  R4d Bonferroni band;  TT09 Tibshirani-Tibshirani 2009 fold-wise bias estimate;  G18 Guan (2018) split-based
  estimator;  Ladder (Blum-Hardt 2015) rounded running best.
Protocols that change what is delivered (Tier B): R2/R2' (search on part of S, report on the rest; R2' also drops
the demo reservoir from the report set) and R3 (F-fold cross-fitting of the whole search; estimates the procedure).
"""
import numpy as np
from scipy.stats import norm
from core import PROCS, argmax_tb, k_eff

Z95 = 1.959964


def wald(p, n):
    se = np.sqrt(max(p * (1 - p), 1e-4) / n)
    return p - Z95 * se, p + Z95 * se


def _acc_folds(Y, F, rng):
    n = Y.shape[0]
    perm = rng.permutation(n)
    folds = np.array_split(perm, F)
    return np.stack([Y[f].mean(0) for f in folds]), np.array([len(f) for f in folds])


def est_tt09(Y, j, rng, F=10):
    A, nf = _acc_folds(Y, F, rng)
    m = (A * nf[:, None]).sum(0) / nf.sum()
    js = argmax_tb(m, rng)
    jk = np.array([argmax_tb(A[f], rng) for f in range(F)])
    bias = np.mean(A[np.arange(F), jk] - A[:, js])
    return m[js] - bias


def est_g18(Y, rng, reps=10, K=2):
    n = Y.shape[0]; out = []
    for _ in range(reps):
        A, nf = _acc_folds(Y, K, rng)
        m = A.mean(0); js = argmax_tb(m, rng)
        d = []
        for k in range(K):
            jk = argmax_tb(A[k], rng)
            oth = np.delete(A[:, jk], k).mean()
            d.append(A[k, jk] - oth)
        out.append(m[js] - np.sqrt(1.0 / K) * np.mean(d))
    return float(np.mean(out))


def est_ob(Y, rng, B=100):
    """Optimism bootstrap: re-apply argmax to question-resampled traces. Returns (corrected, optimism)."""
    n = Y.shape[0]; m = Y.mean(0); opt = []
    for _ in range(B):
        ix = rng.integers(0, n, n)
        mb = Y[ix].mean(0); jb = argmax_tb(mb, rng)
        opt.append(mb[jb] - m[jb])
    o = float(np.mean(opt))
    return m[argmax_tb(m, rng)] - o, o


def est_eb(Y, j):
    """Empirical Bayes on paired deviations: d_k = m_k - mean_k m, shrunk by tau2/(tau2+se2_k); selected config's
    fresh accuracy = grand mean + shrunk deviation. Sampling variance of d_k from the paired residuals."""
    n, K = Y.shape
    m = Y.mean(0); mbar = m.mean(); d = m - mbar
    if K < 3: return m[j]
    Z = Y - Y.mean(1, keepdims=True)
    se2 = (Z ** 2).sum(0) / (n * (n - 1)) * (K / (K - 1))
    tau2 = max(0.0, (d ** 2).sum() / (K - 1) - se2.mean())
    sh = tau2 / (tau2 + se2[j]) if (tau2 + se2[j]) > 0 else 0.0
    return mbar + sh * d[j]


def band_cck(Y, j, rng, B=500, alpha=0.05):
    """Simultaneous band over all evaluated configs by the Gaussian multiplier bootstrap of max |t| (CCK 2013)."""
    n, K = Y.shape
    m = Y.mean(0); sd = Y.std(0, ddof=1); sd = np.maximum(sd, 1e-6)
    E = rng.standard_normal((B, n))
    T = np.abs(E @ (Y - m) / (np.sqrt(n) * sd)).max(1)
    c = np.quantile(T, 1 - alpha)
    se = sd[j] / np.sqrt(n)
    return m[j] - c * se, m[j] + c * se


def band_bonf(Y, j, alpha=0.05):
    n, K = Y.shape
    m = Y.mean(0)[j]; se = max(Y[:, j].std(ddof=1), 1e-6) / np.sqrt(n)
    c = norm.ppf(1 - alpha / (2 * K))
    return m - c * se, m + c * se


def est_ladder(Y, rng):
    """Ladder (Blum & Hardt 2015) on the evaluation order, step eta = n^(-1/3) on the loss scale."""
    n, K = Y.shape; eta = n ** (-1.0 / 3.0)
    best = np.inf
    for k in range(K):
        loss = 1.0 - Y[:, k].mean()
        if loss < best - eta: best = np.round(loss / eta) * eta
    return float(np.clip(1.0 - best, 0.0, 1.0)) if np.isfinite(best) else float(1.0 - (1.0 - Y[:, 0].mean()))


def tier_a(pool, S, tr, rng, demo_gen, rows):
    """Fixed-selection estimators for the config selected on all of S."""
    Y = tr.Y; j = tr.selcol; n = Y.shape[0]
    full = not np.isnan(Y).any()
    r0 = Y[:, j].mean(); lo, hi = wald(r0, n); rows.append(("R0", r0, lo, hi, tr.sel))
    # R1: the optimizer's own validation split = S minus the demo reservoir (equals R0 when no demos are used)
    mask = ~np.isin(S, pool.R)
    r1 = Y[mask, j].mean(); lo, hi = wald(r1, int(mask.sum())); rows.append(("R1", r1, lo, hi, tr.sel))
    if not full: return
    ob, o = est_ob(Y, rng); lo, hi = wald(ob, n); rows.append(("R4a_optboot", ob, lo, hi, tr.sel))
    eb = est_eb(Y, j); lo, hi = wald(eb, n); rows.append(("R4b_eb", eb, lo, hi, tr.sel))
    lo, hi = band_cck(Y, j, rng); rows.append(("R4c_cck_band", Y[:, j].mean(), lo, hi, tr.sel))
    lo, hi = band_bonf(Y, j); rows.append(("R4d_bonferroni", Y[:, j].mean(), lo, hi, tr.sel))
    t = est_tt09(Y, j, rng); lo, hi = wald(t, n); rows.append(("TT09", t, lo, hi, tr.sel))
    g = est_g18(Y, rng); lo, hi = wald(g, n); rows.append(("G18", g, lo, hi, tr.sel))
    l = est_ladder(Y, rng); lo, hi = wald(l, n); rows.append(("Ladder", l, lo, hi, tr.sel))


def tier_b(pool, S, cand, proc, params, K, rng, demo_gen, rows, frac=0.5, F=5):
    """R2, R2' (split S) and R3 (cross-fitting): each runs the whole search itself."""
    n = len(S)
    perm = rng.permutation(n); na = int(round(n * frac))
    Sa, Sb = S[np.sort(perm[:na])], S[np.sort(perm[na:])]
    tra = PROCS[proc](pool, Sa, cand, K, rng, **params)
    c = tra.sel
    pb = pool.X[Sb, c].mean(); lo, hi = wald(pb, len(Sb)); rows.append(("R2", pb, lo, hi, c))
    Sb2 = Sb[~np.isin(Sb, pool.R)]
    pb2 = pool.X[Sb2, c].mean(); lo, hi = wald(pb2, len(Sb2)); rows.append(("R2p", pb2, lo, hi, c))
    # R3: F-fold cross-fitting of the whole procedure; delivered config = the one selected on all of S
    perm = rng.permutation(n); folds = np.array_split(perm, F); accs = []
    for f in folds:
        tr_idx = np.setdiff1d(np.arange(n), f)
        trf = PROCS[proc](pool, S[tr_idx], cand, K, rng, **params)
        accs.append(pool.X[S[f], trf.sel].mean())
    r3 = float(np.average(accs, weights=[len(f) for f in folds]))
    lo, hi = wald(r3, n)
    rows.append(("R3", r3, lo, hi, None))      # delivered config filled by the caller (selected on full S)
