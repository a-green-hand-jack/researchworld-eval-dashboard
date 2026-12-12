"""Closed-form variances/ratios of the Brief and the full-pool quantities that feed them."""
import numpy as np
from . import learners as Ln


def oof_sq_err(kind, Z, y, seed=0, K=5):
    n = len(y)
    perm = np.random.default_rng(seed).permutation(n)
    out = np.empty(n)
    L = Ln.LinearBasis("spline" if kind == "spline3" else kind).prepare(Z)
    for te in np.array_split(perm, K):
        tr = np.setdiff1d(perm, te, assume_unique=True)
        c = L.fit(Z[tr], y[tr]); out[te] = L.B(Z[te]) @ c
    return (y - out) ** 2


def pool_numbers(y, Z):
    """a = V_r/sigma^2 (OOF spline3 in f vs OOF affine; and add3 with X), beta, V_f, sigma^2 (spline3 OOF MSE)."""
    ea = oof_sq_err("affine", Z[:, :1], y); es = oof_sq_err("spline3", Z[:, :1], y)
    ex = oof_sq_err("add", Z, y)
    f = Z[:, 0]
    beta = np.cov(y, f)[0, 1] / f.var(ddof=1)
    out = dict(Vr_over_sigma2_spline3=ea.mean() / es.mean() - 1, Vr_over_sigma2_add3=ea.mean() / ex.mean() - 1,
               beta=beta, Vf=f.var(), sigma2_spline3=es.mean(), var_Y=y.var())
    return out


def variances(a, s_beta2Vf_over_s2, beta, Vf, n, N, lam=None):
    """Variances in units of sigma^2 (sigma^2=1): V_r=a.  Returns dict with eff, ppipp_free (lambda*), ppipp_clipped
    (lambda*=min(max(beta N/(n+N),0),1)), ppi (lambda=1), classical.  Vf given in sigma^2 units (Vf/sigma^2)."""
    Vr = a
    def var_lam(l): return (1 + Vr + (beta - l) ** 2 * Vf) / n + l**2 * Vf / N
    lam_star = beta * N / (n + N)
    return dict(eff=1 / n + (Vr + beta**2 * Vf) / (n + N), ppipp_free=var_lam(lam_star),
                ppipp=var_lam(min(max(lam_star, 0.0), 1.0)), ppi=var_lam(1.0), classical=var_lam(0.0))


def predicted_ratio(a, beta, Vf_over_s2, n, N):
    """Predicted width ratio (efficient / PPI++) from population quantities, before the cost of learning.
    a = V_r/sigma^2 (clipped at 0), Vf_over_s2 = V_f/sigma^2."""
    v = variances(max(a, 0.0), None, beta, Vf_over_s2, n, N)
    return dict(ratio_vs_ppipp=np.sqrt(v["eff"] / v["ppipp"]), ratio_vs_free=np.sqrt(v["eff"] / v["ppipp_free"]))
