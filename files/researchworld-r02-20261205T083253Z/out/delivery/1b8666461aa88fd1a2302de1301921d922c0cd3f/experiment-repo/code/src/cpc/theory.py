"""P2: predicted conditional coverage of split conformal on the simplex.

Statement. Fix the predictor yhat(.) and score s. Split CP's threshold converges (n_cal -> inf) to the (1-alpha) quantile q of the
score *marginalised over x*:  P_x P_{y|x}( s(y, yhat(x)) <= q ) = 1 - alpha.  Its conditional coverage at x is
        c(x) = P_{y|x}( s(y, yhat(x)) <= q ),
which is generally not 1-alpha: it is the conditional cdf of the score at q.  Under Dirichlet noise Var y_i = mu_i(1-mu_i)/(kappa+1)
and Var log(y_i/y_j) = psi1(alpha_i)+psi1(alpha_j), so the conditional score distribution depends on the position of mu(x) on the simplex;
the sign of c(x) - (1-alpha) near the boundary is predicted by comparing the conditional score scale at x with the marginal scale.
  * exact for D = 2 (Beta law: c(x) by the regularised incomplete Beta function) with the true mean;
  * D >= 3: c(x) computed by Monte Carlo from the *true* conditional law (numerical, error ~ 1/sqrt(N)),
    with yhat = population-limit of the fitted predictor (equal to mu(x) if the mean model is well specified);
  * 'normal_clr': normal approximation of clr(y) with exact Dirichlet mean psi(alpha) and covariance G diag(psi1(alpha)) G - psi1(alpha_0) G 11' G.
No simulation result enters these functions: they use the population only (config, seed) and are run before the experiments.
"""
import numpy as np
from scipy.special import betainc, digamma, polygamma
from scipy.optimize import brentq
from .gen import Population, fit_predictor
from . import scores as S
from .evalm import slice_labels
from .simplex import clr

def population_predictor(pop: Population, n=200_000, seed=777):
    rng = np.random.default_rng(seed); X, Y = pop.sample(rng, n)
    return fit_predictor(X, Y, pop.cfg.predictor)

def predict_cells(cfg, score_names=("L2", "TV", "Hel", "KL", "Ait"), N=1_000_000, seed=2024, eps=1e-3, normal_clr=False):
    """Returns list of dict rows: score, scheme, slice, min_mean, cov_pred, gap_pred (= cov_pred - (1-alpha)), q."""
    pop = Population(cfg); f = population_predictor(pop)
    rng = np.random.default_rng(seed)
    X = pop.sample_x(rng, N); Yh = f(X)
    if normal_clr:
        a = pop.alpha_x(X)
        # covariance of clr: G(diag psi1(a) - psi1(a0) 11')G ; sample via z = clr part: log y ~ N(psi(a), diag psi1 - psi1(a0) 11')
        v = polygamma(1, a)
        z = digamma(a) + np.sqrt(v) * rng.standard_normal(a.shape)
        # the common-factor term -psi1(alpha_0) 11' is annihilated by the clr centring, so it is omitted
        Ycl = z - z.mean(1, keepdims=True)
        out_s = {"Ait": np.sqrt(((Ycl - clr(Yh)) ** 2).sum(1))}
    else:
        Y = pop.sample_y(rng, X)
        out_s = {k: S.SCORES[k](Y, Yh, eps=eps) for k in score_names}
    lab = slice_labels(Yh); rows = []
    for k, s in out_s.items():
        q = np.quantile(s, 1 - cfg.alpha); cov = (s <= q).astype(float)
        for sch, l in lab.items():
            for j in range(l.max() + 1):
                sel = l == j
                rows.append(dict(score=k, scheme=sch, slice=j, min_mean=float(Yh[sel].min(1).mean()), cov_pred=float(cov[sel].mean()),
                                 gap_pred=float(cov[sel].mean() - cov.mean()), q=float(q), n=int(sel.sum())))
    return rows

def predict_D2_exact(cfg, score="L2", N=400_000, seed=2024):
    """D=2 exact (up to the x-average): c(x) from the incomplete Beta function, q by root finding on the x-average. L2 or TV/Hel via y1 only."""
    assert cfg.D == 2 and cfg.law == "dirichlet" and cfg.mis == 0 and cfg.count_m == 0
    pop = Population(cfg); rng = np.random.default_rng(seed); X = pop.sample_x(rng, N)
    a = pop.alpha_x(X); m1 = a[:, 0] / a.sum(1)
    # L2: sqrt(2)|y1-m1|<=q ; TV: |y1-m1|<=q ; Hel: monotone in |sqrt(y1)-sqrt(m1)| and |sqrt(1-y1)-sqrt(1-m1)| -> use L2 only for exactness
    assert score in ("L2", "TV")
    scale = np.sqrt(2) if score == "L2" else 1.0
    def cond(q):
        lo = np.clip(m1 - q / scale, 0, 1); hi = np.clip(m1 + q / scale, 0, 1)
        return betainc(a[:, 0], a[:, 1], hi) - betainc(a[:, 0], a[:, 1], lo)
    q = brentq(lambda q: cond(q).mean() - (1 - cfg.alpha), 1e-6, 2.0)
    return X, m1, cond(q), q
