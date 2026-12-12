"""Core library: simplex geometry, compositional DGPs, predictors, conformal scores/regions, diagnostics."""
import numpy as np
from scipy.special import gammaln

# ----------------------------------------------------------------------------- geometry
def ilr_basis(D):
    """Orthonormal basis V (D x D-1) of the hyperplane 1^perp (Helmert contrasts)."""
    V = np.zeros((D, D - 1))
    for j in range(1, D):
        V[:j, j - 1] = 1.0 / j
        V[j, j - 1] = -1.0
        V[:, j - 1] *= np.sqrt(j / (j + 1.0))
    return V

def softmax(z):
    z = z - z.max(-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(-1, keepdims=True)

def smooth(y, eps):
    D = y.shape[-1]
    return (y + eps) / (1.0 + D * eps)

def clr(y):
    l = np.log(y)
    return l - l.mean(-1, keepdims=True)

def ilr(y, V):
    return clr(y) @ V

def proj_simplex(v):
    """Euclidean projection of rows of v onto the probability simplex."""
    n, D = v.shape
    u = -np.sort(-v, axis=1)
    css = np.cumsum(u, axis=1) - 1.0
    k = np.arange(1, D + 1)
    cond = u - css / k > 0
    rho = cond.sum(1)
    theta = css[np.arange(n), rho - 1] / rho
    return np.maximum(v - theta[:, None], 0.0)

# ----------------------------------------------------------------------------- distances / scores
EPS_AIT = 1e-3   # primary zero-replacement constant for Aitchison distance
KINDS = ['euc', 'l1', 'hel', 'kl', 'ait']

def dist(kind, yh, y, eps=EPS_AIT):
    """Distance between prediction yh and outcome y along the last axis (broadcasting)."""
    if kind == 'euc':
        return np.sqrt(((y - yh) ** 2).sum(-1))
    if kind == 'l1':
        return np.abs(y - yh).sum(-1)
    if kind == 'hel':
        return np.sqrt(((np.sqrt(y) - np.sqrt(yh)) ** 2).sum(-1))
    if kind == 'kl':   # KL(y || yh), 0 log 0 = 0
        yhc = np.maximum(yh, 1e-10)
        with np.errstate(divide='ignore', invalid='ignore'):
            t = np.where(y > 0, y * (np.log(np.where(y > 0, y, 1.0)) - np.log(yhc)), 0.0)
        return t.sum(-1)
    if kind == 'ait':  # Aitchison distance after additive zero replacement
        a, b = clr(smooth(y, eps)), clr(smooth(yh, eps))
        return np.sqrt(((a - b) ** 2).sum(-1))
    raise ValueError(kind)

def conf_quantile(s, alpha):
    """Split-conformal threshold: ceil((n+1)(1-alpha))-th smallest score, +inf if rank > n."""
    n = len(s)
    k = int(np.ceil((n + 1) * (1 - alpha)))
    if k > n:
        return np.inf
    return np.partition(s, k - 1)[k - 1]

def weighted_conf_thresholds(s, w, w_test, alpha):
    """Weighted split conformal (Tibshirani et al. 2019): per-test-point threshold. w: cal weights, w_test: test weights."""
    o = np.argsort(s)
    s_o, cw = s[o], np.cumsum(w[o])
    W = cw[-1]
    target = (1 - alpha) * (W + w_test)
    idx = np.searchsorted(cw, target, side='left')
    q = np.where(idx >= len(s), np.inf, s_o[np.minimum(idx, len(s) - 1)])
    return q

# ----------------------------------------------------------------------------- DGPs
class World:
    """Fixed regression world: x in [-1,1]^p, mean log-ratio eta(x) = A tanh(B x + c)."""
    def __init__(self, D, world_seed, p=5, h=8, scale=1.3):
        r = np.random.default_rng([777, D, world_seed])
        self.D, self.p, self.V = D, p, ilr_basis(D)
        self.B = r.normal(size=(p, h)); self.c = r.normal(size=h) * 0.5
        self.A = r.normal(size=(h, D - 1))
        xs = r.uniform(-1, 1, size=(4000, p))
        e = np.tanh(xs @ self.B + self.c) @ self.A
        self.mu, self.sd = e.mean(0), e.std(0) + 1e-9   # standardise so each ilr coordinate has sd=scale
        self.scale = scale

    def eta(self, x):
        e = np.tanh(x @ self.B + self.c) @ self.A
        return (e - self.mu) / self.sd * self.scale

    def mean_comp(self, x):
        return softmax(self.eta(x) @ self.V.T)

NOISES = ['ln', 'dir', 'eucp']   # logistic-normal, Dirichlet, projected-Euclidean-Gaussian
NOISE_PAR = dict(ln=0.45, dir=25.0, eucp=0.07)   # sigma0 (ilr), kappa0, sigma0 (Euclid per coordinate)

def draw_x(rng, n, p, tau=0.0):
    x = rng.uniform(-1, 1, size=(n, p))
    if tau != 0.0:   # exponential tilt exp(tau*x1) on first coordinate, inverse-cdf sampling
        u = rng.uniform(size=n)
        x[:, 0] = np.log(np.exp(-tau) + u * (np.exp(tau) - np.exp(-tau))) / tau
    return x

def tilt_weight(x, tau):
    return np.exp(tau * x[:, 0]) if tau != 0.0 else np.ones(len(x))

def gen_y(world, x, noise, het, rng):
    D, n = world.D, len(x)
    gam = 1.0 if het else 0.0
    f = np.exp(gam * x[:, 0])   # scale multiplier
    if noise == 'ln':
        z = world.eta(x) + NOISE_PAR['ln'] * f[:, None] * rng.normal(size=(n, D - 1))
        return softmax(z @ world.V.T)
    m = world.mean_comp(x)
    if noise == 'dir':
        kappa = NOISE_PAR['dir'] / f**2     # variance of Dirichlet ~ 1/(kappa+1)
        a = np.maximum(m * kappa[:, None], 1e-3)
        g = rng.gamma(a)
        g = np.maximum(g, 1e-300)
        return g / g.sum(1, keepdims=True)
    if noise == 'eucp':
        return proj_simplex(m + NOISE_PAR['eucp'] * f[:, None] * rng.normal(size=(n, D)))
    raise ValueError(noise)

# ----------------------------------------------------------------------------- predictors
def fit_predictor(kind, X, Y, V, seed, epochs=400, hidden=64, eps_pred=1e-3, wd=1e-4, lr=5e-3):
    """Small MLP. kind='ce': softmax output trained with soft-label cross-entropy (estimates arithmetic mean).
    kind='ilr': linear output in ilr coordinates trained by MSE on ilr(smooth(y)) (estimates Aitchison centre)."""
    import torch, torch.nn as nn
    torch.set_num_threads(1); torch.manual_seed(seed)
    D = Y.shape[1]
    out = D if kind == 'ce' else D - 1
    net = nn.Sequential(nn.Linear(X.shape[1], hidden), nn.Tanh(), nn.Linear(hidden, hidden), nn.Tanh(), nn.Linear(hidden, out))
    Xt = torch.tensor(X, dtype=torch.float32)
    if kind == 'ce':
        Yt = torch.tensor(Y, dtype=torch.float32)
    else:
        Yt = torch.tensor(ilr(smooth(Y, eps_pred), V), dtype=torch.float32)
    opt = torch.optim.Adam(net.parameters(), lr=lr, weight_decay=wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, epochs)
    for _ in range(epochs):
        opt.zero_grad()
        o = net(Xt)
        loss = -(Yt * torch.log_softmax(o, 1)).sum(1).mean() if kind == 'ce' else ((o - Yt) ** 2).sum(1).mean()
        loss.backward(); opt.step(); sched.step()
    net.eval()
    Vt = torch.tensor(V, dtype=torch.float32)
    def predict(Xn):
        with torch.no_grad():
            o = net(torch.tensor(Xn, dtype=torch.float32))
            p = torch.softmax(o, 1) if kind == 'ce' else torch.softmax(o @ Vt.T, 1)
        p = p.numpy().astype(np.float64)
        p = np.maximum(p, 1e-12)
        return p / p.sum(1, keepdims=True)
    return predict

def fit_scale(feat_s, d_s, seed=0):
    """Scale model sigma(x): gradient boosting regression of distance on features, floored at 0.2*median."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    m = HistGradientBoostingRegressor(max_iter=80, learning_rate=0.08, max_leaf_nodes=8, min_samples_leaf=30, random_state=seed)
    m.fit(feat_s, d_s)
    floor = 0.2 * np.median(d_s) + 1e-12
    return lambda F: np.maximum(m.predict(F), floor)

# ----------------------------------------------------------------------------- diagnostics
def wsc(cover, X, dirs, delta=0.2):
    """Worst-slab coverage (Cauchois et al.): min over given directions of the min coverage over contiguous slabs holding >= delta of the points."""
    n = len(cover)
    w = int(np.ceil(delta * n))
    T = X @ dirs                    # n x K
    o = np.argsort(T, axis=0)
    c = cover[o].astype(float)      # n x K
    cs = np.vstack([np.zeros((1, c.shape[1])), np.cumsum(c, 0)])
    win = (cs[w:] - cs[:-w]) / w
    return win.min()

def rand_dirs(rng, p, K=100):
    v = rng.normal(size=(p, K))
    return v / np.linalg.norm(v, axis=0, keepdims=True)

def strata_cov(cover, key, nb=3):
    """Coverage within equal-count bins (terciles) of a scalar key; returns array of length nb."""
    qs = np.quantile(key, np.linspace(0, 1, nb + 1)[1:-1])
    b = np.searchsorted(qs, key, side='right')
    return np.array([cover[b == i].mean() for i in range(nb)])

# ---- Dirichlet importance-sampling for Lebesgue fraction of a region
def dir_logpdf(y, a):
    return gammaln(a.sum(-1)) - gammaln(a).sum(-1) + ((a - 1) * np.log(np.maximum(y, 1e-300))).sum(-1)

def log_simplex_vol(D):
    return -gammaln(D)    # lambda(Delta) = 1/(D-1)! in the coordinates (y_1..y_{D-1})

def strata_rank(cover, key, nb=3):
    """Coverage within equal-count bins of a scalar key, bins formed by rank (robust to ties)."""
    n = len(key)
    rk = np.empty(n, dtype=int); rk[np.argsort(key, kind='stable')] = np.arange(n)
    b = (rk * nb) // n
    return np.array([cover[b == i].mean() for i in range(nb)])
