"""Synthetic composition generators: x in [-1,1]^3 -> centre p(x) on the simplex -> noisy composition y.

Families (name -> noise mechanism):
  ln        logistic-normal, y = softmax(log p + s*eps)                    (beta = 1)
  hln       heteroscedastic logistic-normal, s(x) = s*exp(0.8*x1)          (beta = 1, x-dependent scale)
  dir       Dirichlet(c p)                                                 (beta ~ 1/2)
  mult      multinomial(N, p)/N, exact zeros                               (beta = 1/2)
  zidir     Dirichlet(c p) thresholded below tau/K and renormalised         (beta ~ 1/2, exact zeros)
  pow25/75  y = softmax(log p + min(s p^(beta-1), SIGCAP) eps)             (sd(y_i) ~ p_i^beta, capped)
  mixed     beta = 0.25 for the first half of the components, 0.75 for the rest
  gp25/gp75 Gamma-power: g_i ~ Gamma(shape c p_i^kappa, scale p_i/shape), y = g/sum g; beta = 1 - kappa/2, no cap (rev. 4)
  hdir      Dirichlet(c exp(-0.8 x1) p(x)): x-driven concentration (S mechanism, rev. 4)
  cdir      Dirichlet(c m_k p(x)), m_k = exp(-0.8 + 1.6 (k-1)/(K-1)), k = argmax_i p_i(x): class-driven scale (S mechanism)
  pe        Dirichlet(c p(x)) noise, homoscedastic; the predictor is fitted without x3 (predictor-error-driven S, run_rep_fact)
  hmis      Dirichlet(c exp(-(0.8 h(x) + 0.6 u)) p(x)), h = sign(sin 6x1 sin 6x2), u a 4th covariate hidden from all scorers
  hln2      (rev. 5, H16) logistic-normal with log s(x) = log par + 0.8 tanh(3 (x1 - x2))
  hdir2     (rev. 5) Dirichlet(c exp(0.8 tanh(3 (x2 - 0.5))) p(x))
  cdir2     (rev. 5) Dirichlet(c m_k p(x)), m_k in {0.5, 1, 2} by argmax class through a fixed random assignment (K-specific permutation mod 3)
  pe2       (rev. 5) Dirichlet(c exp(0.8 tanh(3 (x3 - x4))) p(x)); predictor and every scorer see only (x1, x2): x3 is omitted and x4 is a 4th hidden covariate
  hmix2     (rev. 5) gp75 (Gamma-power, G) with concentration multiplier exp(-1.6 tanh(3 (x1 - x2))): noise sd multiplier exp(0.8 tanh(3 (x1 - x2))) as hln2 (S)
  hadd      (rev. 5, H13 positive control) y = Euclidean projection onto the simplex of p(x) + s(x) eps, eps ~ N(0, I_K), s(x) = par exp(0.8 tanh(3 (x1 - x2)));
            par replaces the brief's 0.03 and is tuned per (K, TV) like every other generator
  hln3      (rev. 6, H18) logistic-normal with log s(x) = log par + 0.8 (2 exp(-3 (x1^2 + x2^2)) - 1)   (radial bump)
  hdir3     (rev. 6) Dirichlet(c exp(-0.8 sin(pi x1)) p(x))
  cdir3     (rev. 6) Dirichlet(c m_k p(x)), m_k = CDIR3_LEVELS[CDIR3_PERM[k mod 4]] with k = argmax_i p_i(x); levels {0.4, 0.8, 1.6, 3.2}
  pe3       (rev. 6) Dirichlet(c exp(0.8 tanh(6 x3 x4)) p(x)); predictor and every scorer see only (x1, x2); x3 omitted, x4 hidden (scale outside every feature)
  hmix3     (rev. 6) gp25 (Gamma-power kappa = 1.5, G) with concentration multiplier exp(-1.6 g(x)), g = 2 exp(-3 (x1^2 + x2^2)) - 1 (noise sd multiplier as hln3: S)
  gp35/gp65 (rev. 7, H19) Gamma-power with beta = 0.35, 0.65 (kappa = 1.3, 0.7); G only
  hadd2     (rev. 7) y = Euclidean projection of p(x) + s(x) eps, s(x) = par exp(0.8 cos(2 x1 + x2)); par tuned per (K, TV) (replaces the brief's 0.03, as hadd)
  hln4      (rev. 7) logistic-normal with log s(x) = log par + 0.8 sin(2 x1) cos(x2)
  cdir4     (rev. 7) Dirichlet(c m_k p(x)), m_k = CDIR4_LEVELS[CDIR4_PERM[k mod 4]], levels {0.5, 1, 2, 4}, k = argmax_i p_i(x)
  hmix4     (rev. 7) gp65 (kappa = 0.7, G) with concentration multiplier exp(-1.6 sin(2 x2)) (noise sd multiplier exp(0.8 sin(2 x2)); S)
  hmix5     (rev. 7) gp35 (kappa = 1.3, G) with concentration multiplier exp(-1.6 tanh(3 (x1 - x3))) (noise sd multiplier exp(0.8 tanh(3 (x1 - x3))); S)
  hadd3     (rev. 9, H20) y = Euclidean projection of p(x) + s(x) eps, s(x) = par exp(0.8 sin(3 x1) x2); par tuned per (K, TV)
  hadd3d10  (rev. 9, B2) as hadd3 with d = 10 covariates uniform on [-1,1]^10; p(x) and s(x) use x1, x2, x3 only (x4 .. x10 are irrelevant)
  hadd3h    (rev. 9, B3) additive noise with s(x) = par exp(0.8 tanh(6 x3 x4)); x4 is a 4th covariate that no predictor, estimator or evaluation family sees (the oracle scale sees it)
  hln5      (rev. 9, H20) logistic-normal with log s(x) = log par + 0.8 cos(3 x2) x3
  hmix6     (rev. 9, H20) gp65 (kappa = 0.7, G) with concentration multiplier exp(-1.6 sin(3 x1)) (noise sd multiplier exp(0.8 sin(3 x1)); S)
  pscale    audit family: additive tangent noise with sd s(p) = par * p_min * exp(0.3 entropy(p)) (a pure scale family in p only)
  lt        heavy-tailed: logistic-t (df=3) noise                          (stress cell, exploratory)
  gclip     additive Gaussian noise clipped to the simplex and renormalised (stress cell, exploratory)
The scale parameter s (or c, N) is tuned per (family, K) so that the median total-variation distance
between y and the centre p equals a target (0.05, 0.10, 0.20).
"""
import numpy as np
from scipy.special import softmax, gammaln

SIGCAP = 2.5   # was 1.5 in the first E2 run: at K=3, TV=.20 the cap bound, so pow25/pow75/mixed collapsed to one homoscedastic law (see results/NOTES)
ZI_TAU = 0.15   # zero-inflation threshold of the 'zidir' family (components below ZI_TAU/K are set to exact zero)
LOGISTIC_FAMILIES = {"ln", "hln", "hln2", "hln3", "hln4", "hln5", "pow25", "pow75", "mixed", "lt"}   # centre = Aitchison centre


def feats(x, degree=3):
    """Polynomial features of x in R^3 (incl. intercept)."""
    n = x.shape[0]
    cols = [np.ones(n)]
    x1, x2, x3 = x[:, 0], x[:, 1], x[:, 2]
    base = [x1, x2, x3]
    cols += base
    if degree >= 2:
        for i in range(3):
            for j in range(i, 3):
                cols.append(base[i] * base[j])
    if degree >= 3:
        for i in range(3):
            for j in range(i, 3):
                for k in range(j, 3):
                    cols.append(base[i] * base[j] * base[k])
    return np.stack(cols, 1)


class Population:
    """Fixed true mean function p(x) for a given K (function seed), data redrawn per replicate."""

    def __init__(self, K, fseed=0, sharp=None):
        self.K = K
        rng = np.random.default_rng(1000 + 17 * K + fseed)
        self.sharp = (2.0 if K == 3 else 1.9) if sharp is None else sharp
        nf = feats(np.zeros((1, 3)), 2).shape[1]
        self.Th = rng.normal(size=(nf, K))
        self.omega = rng.uniform(1.5, 3.0, size=K)
        self.phase = rng.uniform(0, 2 * np.pi, size=K)
        Z = self._rawlogit(rng.uniform(-1, 1, (4000, 3)))
        self.mu, self.sd = Z.mean(0), Z.std(0)

    def _rawlogit(self, x):
        F2 = feats(x, 2)
        return F2 @ self.Th + 0.7 * np.sin(self.omega[None, :] * x[:, [0]] + self.phase[None, :])

    def logit(self, x):
        Z = (self._rawlogit(x) - self.mu) / self.sd * self.sharp
        return Z - Z.mean(1, keepdims=True)

    def centre(self, x):
        return softmax(self.logit(x), axis=1)


def _tv(y, p):
    return 0.5 * np.abs(y - p).sum(1)


CDIR2_LEVELS = np.array([0.5, 1.0, 2.0])


def CDIR2_PERM(K):
    """fixed random permutation of the K classes; the class level is CDIR2_LEVELS[perm[k] % 3] (K=3: a permutation of the three levels)."""
    return np.random.default_rng(2024 + K).permutation(K)


CDIR3_LEVELS = np.array([0.4, 0.8, 1.6, 3.2])
CDIR3_PERM_SEED = 18003                                  # recorded in results/h18_protocol.md before the full run
CDIR3_PERM = np.random.default_rng(CDIR3_PERM_SEED).permutation(4)


CDIR4_LEVELS = np.array([0.5, 1.0, 2.0, 4.0])
CDIR4_PERM_SEED = 19004                                  # recorded in results/h19_protocol.md before any H19 cell ran; not selected on outcomes
CDIR4_PERM = np.random.default_rng(CDIR4_PERM_SEED).permutation(4)


def _g3(x):
    """H18 radial bump in log-scale units: g in [-1, 1]."""
    return 2.0 * np.exp(-3.0 * (x[:, 0] ** 2 + x[:, 1] ** 2)) - 1.0


def project_simplex(v):
    """Euclidean projection of each row of v onto the probability simplex (sort-based, Duchi et al. 2008)."""
    n, K = v.shape
    u = -np.sort(-v, axis=1)
    css = np.cumsum(u, axis=1) - 1.0
    ind = np.arange(1, K + 1)
    cond = u - css / ind > 0
    rho = cond.sum(1)
    theta = css[np.arange(n), rho - 1] / rho
    return np.maximum(v - theta[:, None], 0.0)


def sample_noise(family, p, x, par, rng):
    """Draw y given centre p (n,K), covariates x, dispersion parameter par."""
    n, K = p.shape
    lp = np.log(p)
    if family == "ln":
        return softmax(lp + par * rng.normal(size=(n, K)), axis=1)
    if family == "hln":
        sc = par * np.exp(0.8 * x[:, [0]])
        return softmax(lp + sc * rng.normal(size=(n, K)), axis=1)
    if family == "lt":
        e = rng.standard_t(3, size=(n, K)) / np.sqrt(3.0)
        return softmax(lp + par * e, axis=1)
    if family in ("pow25", "pow75", "mixed"):
        if family == "pow25":
            beta = np.full(K, 0.25)
        elif family == "pow75":
            beta = np.full(K, 0.75)
        else:
            beta = np.where(np.arange(K) < K // 2, 0.25, 0.75)
        sig = np.minimum(par * p ** (beta[None, :] - 1.0), SIGCAP)
        return softmax(lp + sig * rng.normal(size=(n, K)), axis=1)
    if family == "dir":
        g = rng.gamma(np.maximum(par * p, 1e-300))
        return g / g.sum(1, keepdims=True)
    if family == "zidir":
        g = rng.gamma(np.maximum(par * p, 1e-300))
        y = g / g.sum(1, keepdims=True)
        y = np.where(y < ZI_TAU / K, 0.0, y)
        s = y.sum(1, keepdims=True)
        y = np.where(s > 0, y, p)
        return y / y.sum(1, keepdims=True)
    if family in ("gp25", "gp75"):
        kappa = 1.5 if family == "gp25" else 0.5
        a = np.maximum(par * p ** kappa, 1e-300)
        g = rng.gamma(a) * (p / a)
        s_ = g.sum(1, keepdims=True)
        y = np.where(s_ > 0, g / np.maximum(s_, 1e-300), p)
        return y
    if family in ("hdir", "cdir", "pe", "hmis"):
        if family == "hdir":
            m = np.exp(-0.8 * x[:, 0])
        elif family == "cdir":
            m = np.exp(-0.8 + 1.6 * p.argmax(1) / (K - 1))
        elif family == "hmis":
            h = np.where(np.sin(6 * x[:, 0]) * np.sin(6 * x[:, 1]) >= 0, 1.0, -1.0)
            m = np.exp(-(0.8 * h + 0.6 * x[:, 3]))
        else:
            m = np.ones(n)
        g = rng.gamma(np.maximum(par * m[:, None] * p, 1e-300))
        return g / g.sum(1, keepdims=True)
    if family == "hln2":
        sc = par * np.exp(0.8 * np.tanh(3 * (x[:, 0] - x[:, 1])))[:, None]
        return softmax(lp + sc * rng.normal(size=(n, K)), axis=1)
    if family in ("hdir2", "cdir2", "pe2"):
        if family == "hdir2":
            m = np.exp(0.8 * np.tanh(3 * (x[:, 1] - 0.5)))
        elif family == "cdir2":
            m = CDIR2_LEVELS[CDIR2_PERM(K)[p.argmax(1)] % 3]
        else:
            m = np.exp(0.8 * np.tanh(3 * (x[:, 2] - x[:, 3])))
        g = rng.gamma(np.maximum(par * m[:, None] * p, 1e-300))
        return g / g.sum(1, keepdims=True)
    if family == "hmix2":
        a = np.maximum(par * np.exp(-1.6 * np.tanh(3 * (x[:, 0] - x[:, 1])))[:, None] * p ** 0.5, 1e-300)
        g = rng.gamma(a) * (p / a)
        s_ = g.sum(1, keepdims=True)
        return np.where(s_ > 0, g / np.maximum(s_, 1e-300), p)
    if family == "hln3":
        sc = par * np.exp(0.8 * _g3(x))[:, None]
        return softmax(lp + sc * rng.normal(size=(n, K)), axis=1)
    if family in ("hdir3", "cdir3", "pe3"):
        if family == "hdir3":
            m = np.exp(-0.8 * np.sin(np.pi * x[:, 0]))
        elif family == "cdir3":
            m = CDIR3_LEVELS[CDIR3_PERM[p.argmax(1) % 4]]
        else:
            m = np.exp(0.8 * np.tanh(6 * x[:, 2] * x[:, 3]))
        g = rng.gamma(np.maximum(par * m[:, None] * p, 1e-300))
        return g / g.sum(1, keepdims=True)
    if family == "hmix3":
        a = np.maximum(par * np.exp(-1.6 * _g3(x))[:, None] * p ** 1.5, 1e-300)
        g = rng.gamma(a) * (p / a)
        s_ = g.sum(1, keepdims=True)
        return np.where(s_ > 0, g / np.maximum(s_, 1e-300), p)
    if family in ("gp35", "gp65"):
        kappa = 1.3 if family == "gp35" else 0.7
        a = np.maximum(par * p ** kappa, 1e-300)
        g = rng.gamma(a) * (p / a)
        s_ = g.sum(1, keepdims=True)
        return np.where(s_ > 0, g / np.maximum(s_, 1e-300), p)
    if family in ("hmix4", "hmix5"):
        if family == "hmix4":
            kappa, h = 0.7, np.sin(2 * x[:, 1])
        else:
            kappa, h = 1.3, np.tanh(3 * (x[:, 0] - x[:, 2]))
        a = np.maximum(par * np.exp(-1.6 * h)[:, None] * p ** kappa, 1e-300)
        g = rng.gamma(a) * (p / a)
        s_ = g.sum(1, keepdims=True)
        return np.where(s_ > 0, g / np.maximum(s_, 1e-300), p)
    if family == "hln4":
        sc = par * np.exp(0.8 * np.sin(2 * x[:, 0]) * np.cos(x[:, 1]))[:, None]
        return softmax(lp + sc * rng.normal(size=(n, K)), axis=1)
    if family == "cdir4":
        m = CDIR4_LEVELS[CDIR4_PERM[p.argmax(1) % 4]]
        g = rng.gamma(np.maximum(par * m[:, None] * p, 1e-300))
        return g / g.sum(1, keepdims=True)
    if family in ("hadd3", "hadd3d10"):
        sc = par * np.exp(0.8 * np.sin(3 * x[:, 0]) * x[:, 1])[:, None]
        return project_simplex(p + sc * rng.normal(size=(n, K)))
    if family == "hadd3h":
        sc = par * np.exp(0.8 * np.tanh(6 * x[:, 2] * x[:, 3]))[:, None]
        return project_simplex(p + sc * rng.normal(size=(n, K)))
    if family == "hln5":
        sc = par * np.exp(0.8 * np.cos(3 * x[:, 1]) * x[:, 2])[:, None]
        return softmax(lp + sc * rng.normal(size=(n, K)), axis=1)
    if family == "hmix6":
        a = np.maximum(par * np.exp(-1.6 * np.sin(3 * x[:, 0]))[:, None] * p ** 0.7, 1e-300)
        g = rng.gamma(a) * (p / a)
        s_ = g.sum(1, keepdims=True)
        return np.where(s_ > 0, g / np.maximum(s_, 1e-300), p)
    if family == "hadd2":
        sc = par * np.exp(0.8 * np.cos(2 * x[:, 0] + x[:, 1]))[:, None]
        return project_simplex(p + sc * rng.normal(size=(n, K)))
    if family == "hadd":
        sc = par * np.exp(0.8 * np.tanh(3 * (x[:, 0] - x[:, 1])))[:, None]
        return project_simplex(p + sc * rng.normal(size=(n, K)))
    if family == "pscale":
        ent = -(p * np.log(p)).sum(1)
        s_ = par * p.min(1) * np.exp(0.3 * ent)
        r = rng.normal(size=(n, K))
        r = r - p * r.sum(1, keepdims=True)
        y = np.maximum(p + s_[:, None] * r, 1e-12)
        return y / y.sum(1, keepdims=True)
    if family == "mult":
        N = int(round(par))
        return rng.multinomial(N, p / p.sum(1, keepdims=True)) / N
    if family == "gclip":
        r = par * rng.normal(size=(n, K))
        r = r - p * r.sum(1, keepdims=True)  # tangent-space noise, additive (beta = 0)
        y = np.clip(p + r, 0, None)
        return y / y.sum(1, keepdims=True)
    raise ValueError(family)


# bracket for tuning: dispersion parameter increases noise for these (par=scale) or decreases it (dir: c, mult: N)
_DECREASING = {"cdir4": (0.1, 1e5), "dir": (1.0, 1e5), "zidir": (1.0, 1e5), "mult": (5, 5e5), "hdir": (0.1, 1e5), "cdir": (0.1, 1e5),
               "pe": (0.1, 1e5), "hmis": (0.1, 1e5), "hdir2": (0.1, 1e5), "cdir2": (0.1, 1e5), "pe2": (0.1, 1e5),
               "hmix2": (0.05, 1e7), "hdir3": (0.1, 1e5), "cdir3": (0.1, 1e5), "pe3": (0.1, 1e5), "hmix3": (0.05, 1e7), "gp25": (0.05, 1e7), "gp75": (0.05, 1e7),
               "gp35": (0.05, 1e7), "gp65": (0.05, 1e7), "hmix4": (0.05, 1e7), "hmix5": (0.05, 1e7), "hmix6": (0.05, 1e7)}
_INCREASING = {"ln": (1e-3, 5), "hln": (1e-3, 5), "hln2": (1e-3, 5), "hln3": (1e-3, 5), "hln4": (1e-3, 5), "hln5": (1e-3, 5), "hadd3": (1e-4, 3), "hadd3d10": (1e-4, 3), "hadd3h": (1e-4, 3), "hadd2": (1e-4, 3), "hadd": (1e-4, 3), "lt": (1e-3, 5), "pow25": (1e-4, 20), "pow75": (1e-4, 20),
               "mixed": (1e-4, 20), "gclip": (1e-4, 1)}
_cache = {}


def tune(family, K, tv, pop=None, seed=0, n=6000):
    """Dispersion such that the median TV(y, centre) equals tv (bisection on a log scale)."""
    key = (family, K, tv, ZI_TAU if family == 'zidir' else None)
    if key in _cache:
        return _cache[key]
    pop = pop or Population(K)
    rng = np.random.default_rng(seed + 99)
    x = rng.uniform(-1, 1, (n, XDIM.get(family, 3)))
    p = pop.centre(x)
    inc = family in _INCREASING
    lo, hi = _INCREASING[family] if inc else _DECREASING[family]

    def med(par):
        if family == "mult":
            par = float(max(1, round(par)))
        r = np.random.default_rng(seed + 5)
        return np.median(_tv(sample_noise(family, p, x, par, r), p))

    for _ in range(40):
        mid = np.sqrt(lo * hi)
        m = med(mid)
        if (m < tv) == inc:
            lo = mid
        else:
            hi = mid
        if family == "mult" and hi / lo < 1.002:
            break
    par = np.sqrt(lo * hi)
    if family == "mult":
        par = float(max(1, round(par)))
    _cache[key] = par
    return par


XDIM = {"hmis": 4, "pe2": 4, "pe3": 4, "hadd3h": 4, "hadd3d10": 10}   # hmis has a 4th covariate that no predictor or scorer sees


def draw(pop, family, par, n, rng):
    x = rng.uniform(-1, 1, (n, XDIM.get(family, 3)))
    p = pop.centre(x)
    y = sample_noise(family, p, x, par, rng)
    return x, p, y


FAMILIES_S = ["hln", "hdir", "cdir", "pe", "hmis"]
FAMILIES_GP = ["gp25", "gp75"]
FAMILIES_H7 = ["ln", "hln", "dir", "zidir", "pow25", "pow75", "mixed"]
FAMILIES_H16B = ["hln2", "hdir2", "cdir2", "pe2", "hmix2"]   # rev. 5 group B (fresh functional forms)
FAMILIES_H16A = ["hln", "hdir", "cdir", "pe", "hmis"]       # rev. 5 group A (re-used forms, new seeds)
FAMILIES_H18 = ["hln3", "hdir3", "cdir3", "pe3", "hmix3"]   # rev. 6 (H18)
FAMILIES_H19 = ["gp35", "gp65", "hadd2", "hln4", "cdir4", "hmix4", "hmix5"]   # rev. 7 (H19)
FAMILIES_H20A = ["hadd3", "hln5", "hmix6"]                      # rev. 9 (H20) part A
FAMILIES_H20B = ["hadd3", "hadd3d10", "hadd3h"]                 # rev. 9 part B: B1 = hadd3 with n_diag = 300, B2, B3
