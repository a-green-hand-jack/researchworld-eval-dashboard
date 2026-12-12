"""Synthetic compositional regression: x ~ N(0, I_p), location mu(x) = softmax(Bx + mis*Q(x)),
y | x ~ Dirichlet(kappa(x) mu(x))  (or logistic-normal), optionally rounded to counts of m annotators."""
from dataclasses import dataclass, asdict, field
import numpy as np
from scipy.optimize import minimize
from .simplex import softmax, closure, clr, zero_replace, sample_dirichlet

@dataclass(frozen=True)
class SynthConfig:
    D: int = 5
    p: int = 5
    kappa: float = 20.0
    s: float = 1.5            # sd of each logit across x: controls boundary mass
    mis: float = 0.0          # amplitude of the nonlinear (quadratic) logit term the linear predictor cannot fit
    law: str = "dirichlet"    # or "logistic_normal"
    ln_sigma: float = 0.5     # logistic-normal: sd of the clr noise
    het: float = 0.0          # kappa(x) = kappa * exp(het * x_1)
    count_m: int = 0          # >0: y rounded to counts of m annotators (exact zeros)
    n_train: int = 2000
    n_fit: int = 1000
    n_cal: int = 500
    n_test: int = 10000
    alpha: float = 0.1
    predictor: str = "arith"  # "arith": cross-entropy fit of the mean; "logratio": OLS in clr coordinates
    cell_seed: int = 12345    # fixes the population (B, Q); replicates redraw data

    def tag(self):
        return "_".join(f"{k}{v}" for k, v in asdict(self).items() if k not in ("n_test", "cell_seed"))

class Population:
    def __init__(self, cfg: SynthConfig):
        self.cfg = cfg; r = np.random.default_rng(cfg.cell_seed)
        c = cfg
        self.B = c.s * r.standard_normal((c.D, c.p)) / np.sqrt(c.p)
        self.Q = r.standard_normal((c.D, c.p)) / np.sqrt(c.p)
        self.Q = self.Q - self.Q.mean(0, keepdims=True)

    def logits(self, X):
        c = self.cfg
        z = X @ self.B.T
        if c.mis:
            z = z + c.mis * ((X ** 2 - 1) @ self.Q.T)
        return z
    def mu(self, X): return softmax(self.logits(X))
    def kappa_x(self, X): return self.cfg.kappa * np.exp(self.cfg.het * X[:, 0])
    def alpha_x(self, X): return self.kappa_x(X)[:, None] * self.mu(X)

    def sample_x(self, rng, n): return rng.standard_normal((n, self.cfg.p))
    def sample_y(self, rng, X):
        c = self.cfg
        if c.law == "dirichlet":
            Y = sample_dirichlet(rng, self.alpha_x(X))
        elif c.law == "logistic_normal":
            Y = softmax(self.logits(X) + c.ln_sigma * rng.standard_normal((len(X), c.D)))
        else: raise ValueError(c.law)
        if c.count_m:
            Y = rng.multinomial(c.count_m, Y / Y.sum(1, keepdims=True)) / c.count_m
        return Y
    def sample(self, rng, n):
        X = self.sample_x(rng, n); return X, self.sample_y(rng, X)

def fit_predictor(X, Y, kind="arith", ridge=1e-4):
    """returns f: X -> yhat (strictly positive compositions)."""
    n, p = X.shape; D = Y.shape[1]; F = np.c_[np.ones(n), X]
    if kind == "logratio":
        T = clr(zero_replace(Y, 1e-3))
        W = np.linalg.solve(F.T @ F + ridge * n * np.eye(p + 1), F.T @ T)
        return lambda X_: softmax(np.c_[np.ones(len(X_)), X_] @ W)
    def fg(w):
        W = w.reshape(p + 1, D); P = softmax(F @ W)
        loss = -(Y * np.log(P + 1e-300)).sum() / n + ridge * (W ** 2).sum()
        g = F.T @ (P - Y) / n + 2 * ridge * W
        return loss, g.ravel()
    r = minimize(fg, np.zeros((p + 1) * D), jac=True, method="L-BFGS-B", options=dict(maxiter=500))
    W = r.x.reshape(p + 1, D)
    return lambda X_: softmax(np.c_[np.ones(len(X_)), X_] @ W)

def draw_replicate(pop: Population, rep: int):
    """One replicate: independent train / fit / calibration / test sets and the fitted predictor."""
    c = pop.cfg
    rng = np.random.default_rng(np.random.SeedSequence([c.cell_seed, rep]))
    Xtr, Ytr = pop.sample(rng, c.n_train)
    f = fit_predictor(Xtr, Ytr, c.predictor)
    out = {}
    for name, n in (("fit", c.n_fit), ("cal", c.n_cal), ("test", c.n_test)):
        X, Y = pop.sample(rng, n); out[name] = (X, Y, f(X))
    return out, f
