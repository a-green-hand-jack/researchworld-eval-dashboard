"""Size of conformal regions under named reference measures on the simplex, by importance sampling.

Measures (densities w.r.t. Lebesgue measure on the first D-1 coordinates; constants cancel in every reported ratio):
  'leb' : uniform on the simplex, normalised so the whole simplex has volume 1   (w = Gamma(D))
  'fr'  : Fisher-Rao / Hellinger geometry, density prod y^{-1/2}, normalised to total mass 1 (= Dirichlet(1/2) law)
  'ait' : Aitchison geometry, density prod y^{-1} (Lebesgue in ilr coordinates up to a constant); infinite total mass, and infinite
          mass for any region touching the boundary -> truncated to {min y >= eps_ait} (reported as a named, eps-dependent quantity).
Proposal: equal-weight mixture of Dirichlet laws centred on yhat (and on the true mean if given) at several concentrations, plus uniform,
plus Dirichlet laws with a floor (tau * centre + c, c in FLOORS), which spread mass around a centre near a vertex (without them the effective sample
size is ~0 for D=10 softmax outputs with components ~1e-9), plus logistic-normal laws centred on yhat in ilr/clr coordinates (sd in LN_SIGMAS). The latter matter for the Aitchison measure, whose density
prod y^{-1} is flat in ilr coordinates: the weight against a logistic-normal component is a Gaussian density, bounded, so regions that reach toward the
boundary (small yhat components) are estimated with usable effective sample size.
"""
import numpy as np
from scipy.special import gammaln, logsumexp
from .simplex import dirichlet_logpdf, sample_dirichlet, softmax

TAUS = (4.0, 16.0, 64.0, 256.0, 1024.0)
LN_SIGMAS = (0.3, 1.0, 3.0)
FLOOR_TAUS = (4.0, 16.0, 64.0); FLOORS = (0.3, 1.0)     # Dirichlet(tau * centre + floor): spread around a near-vertex centre, needed for D >= 10 on saturated softmax outputs

def _log_w(Y, measure, D, eps_ait):
    if measure == "leb": return np.full(len(Y), gammaln(D))
    if measure == "fr": return dirichlet_logpdf(Y, np.full(D, 0.5))
    if measure == "ait":
        lw = -np.log(Y).sum(-1)
        return np.where(Y.min(-1) >= eps_ait, lw, -np.inf)
    raise ValueError(measure)

def _ilr_basis(D):
    """orthonormal basis (D, D-1) of the sum-zero subspace (Helmert)."""
    H = np.zeros((D, D - 1))
    for j in range(1, D): H[:j, j - 1] = 1.0 / j; H[j, j - 1] = -1.0; H[:, j - 1] *= np.sqrt(j / (j + 1.0))
    return H

def _ln_logpdf(Y, centre, sigma, V):
    """log density w.r.t. Lebesgue on the first D-1 coordinates of the logistic-normal law y = closure(exp(clr(centre) + sigma V e)), e ~ N(0, I_{D-1})."""
    D = Y.shape[-1]; ly = np.log(Y); z = (ly - ly.mean(-1, keepdims=True)) @ V; z0 = (np.log(centre) - np.log(centre).mean()) @ V
    return -0.5 * ((z - z0) ** 2).sum(-1) / sigma ** 2 - (D - 1) * np.log(sigma) - 0.5 * (D - 1) * np.log(2 * np.pi) - ly.sum(-1) - 0.5 * np.log(D)

GAUSS_SIGMAS = (0.005, 0.01, 0.02, 0.04, 0.08)       # version 2 of the proposal: isotropic Gaussians in the simplex's plane (see proposal)

def _gauss_logpdf(Y, centre, sigma, V):
    """log density w.r.t. Lebesgue on the first D-1 coordinates of y = centre + sigma V e, e ~ N(0, I_{D-1}), V the Helmert basis (the determinant of its first D-1 rows is 1/sqrt(D) in absolute value)."""
    D = Y.shape[-1]; z = (Y - centre) @ V
    return -0.5 * (z ** 2).sum(-1) / sigma ** 2 - (D - 1) * np.log(sigma) - 0.5 * (D - 1) * np.log(2 * np.pi) + 0.5 * np.log(D)

def proposal(rng, centres, N, taus=TAUS, sigmas=LN_SIGMAS, floor_taus=FLOOR_TAUS, floors=FLOORS, version=1):
    """mixture draws (Dirichlet and logistic-normal components, equal weights); returns Y (N,D), log q(Y) and a boolean mask of the draws that are points of the simplex.
    version=2 adds, for each centre, isotropic Gaussian components centred on it (GAUSS_SIGMAS): the L2 and TV balls (and ellipsoids) of a D=10 region are small and round, and the Dirichlet and
    logistic-normal components are too diffuse for them (effective sample size < 100 for a part of the pairs). A Gaussian draw outside the simplex is invalid and contributes 0 to every estimate
    (q stays a proper density on R^{D-1}, so the estimates stay unbiased). version=1 is the proposal of every result produced before the P3 follow-up runs (valid is all True)."""
    D = centres[0].shape[-1]; V = _ilr_basis(D)
    comps = [("dir", np.full(D, 1.0))] + [("dir", t * np.clip(c, 1e-6, None)) for c in centres for t in taus] + [("ln", (np.clip(c, 1e-12, None), sg)) for c in centres for sg in sigmas] \
        + [("dir", t * np.clip(c, 1e-6, None) + f) for c in centres for t in floor_taus for f in floors]
    if version == 2: comps += [("gauss", (c, sg)) for c in centres for sg in GAUSS_SIGMAS]
    K = len(comps); idx = rng.integers(0, K, N); Y = np.empty((N, D)); valid = np.ones(N, bool)
    for k, (kind, p) in enumerate(comps):
        sel = idx == k; n = int(sel.sum())
        if not n: continue
        if kind == "dir": Y[sel] = sample_dirichlet(rng, np.repeat(p[None], n, 0))
        elif kind == "ln":
            c, sg = p; z = np.log(c) - np.log(c).mean() + sg * rng.standard_normal((n, D - 1)) @ V.T; Y[sel] = softmax(z)
        else:
            c, sg = p; y = c + sg * rng.standard_normal((n, D - 1)) @ V.T; ok = (y > 0).all(-1); y[~ok] = 1.0 / D; Y[sel] = y; valid[np.flatnonzero(sel)[~ok]] = False
    Y = np.clip(Y, 1e-14, None); Y = Y / Y.sum(-1, keepdims=True)
    lqs = [dirichlet_logpdf(Y, p) if kind == "dir" else _ln_logpdf(Y, p[0], p[1], V) if kind == "ln" else _gauss_logpdf(Y, p[0], p[1], V) for kind, p in comps]
    return Y, logsumexp(np.stack(lqs), axis=0) - np.log(K), valid

def region_sizes(methods, yhat, rng, N=20000, mu_true=None, eps_ait=1e-3, measures=("leb", "fr", "ait"), alpha_true=None, version=1):
    """methods: calibrated methods. yhat: (D,). Returns dict method -> dict(vol_<m>, ess_<m>, cov_is, [excess_<m>])."""
    D = len(yhat); centres = [yhat] + ([mu_true] if mu_true is not None else [])
    Y, lq, valid = proposal(rng, centres, N, version=version)
    lw = {m: _log_w(Y, m, D, eps_ait) - lq for m in measures}
    lf_raw = dirichlet_logpdf(Y, alpha_true) if alpha_true is not None else None   # log f, f = true conditional density
    lf = lf_raw - lq if alpha_true is not None else None                           # log (f/q)
    out = {}
    Yh = yhat[None]
    for me in methods:
        inside = (me.score(Y, Yh) <= me.thr(Yh)[0] + 0.0) & valid
        r = {}
        for m in measures:
            u = np.exp(lw[m]) * inside
            r["vol_" + m] = u.mean(); r["ess_" + m] = (u.sum() ** 2 / max((u ** 2).sum(), 1e-300))
        if lf is not None:
            v = np.exp(lf); r["mass_is"] = (v * inside).mean()
            for m in measures:       # oracle HPD region of equal volume in measure m: sort by true density
                order = np.argsort(-(lf_raw - _log_w(Y, m, D, eps_ait)))    # HPD in measure m: density of y wrt that measure
                cu = np.cumsum(np.exp(lw[m])[order]) / N; V = r["vol_" + m]
                k = np.searchsorted(cu, V); k = min(k, N - 1)
                r["oracle_mass_" + m] = (v[order][:k + 1]).sum() / N
                r["excess_" + m] = r["oracle_mass_" + m] - r["mass_is"]
        out[me.name] = r
    return out

def grid_volume_D3(score_fn, yhat, q, measure="leb", n=3000, eps_ait=1e-3):
    """Deterministic check at D=3: midpoint rule on a fine lattice over the 2-simplex (first two coords)."""
    h = 1.0 / n; g = (np.arange(n) + 0.5) * h
    Y1, Y2 = np.meshgrid(g, g, indexing="ij"); keep = Y1 + Y2 < 1
    Y = np.stack([Y1[keep], Y2[keep], 1 - Y1[keep] - Y2[keep]], -1); Y = np.clip(Y, 1e-14, None)
    ins = score_fn(Y, yhat[None]) <= q
    w = np.exp(_log_w(Y, measure, 3, eps_ait))
    return float((w * ins).sum() * h * h)
