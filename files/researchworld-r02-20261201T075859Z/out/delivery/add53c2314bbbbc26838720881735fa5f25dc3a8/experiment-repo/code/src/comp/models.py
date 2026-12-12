"""Predictors and auxiliary models, all fitted on the proper-training split only."""
import numpy as np
import torch
from scipy.special import gammaln, digamma
from . import geometry as G

torch.set_num_threads(1)


class MLP(torch.nn.Module):
    def __init__(self, din, dout, h=64):
        super().__init__()
        self.net = torch.nn.Sequential(torch.nn.Linear(din, h), torch.nn.Tanh(),
                                       torch.nn.Linear(h, h), torch.nn.Tanh(),
                                       torch.nn.Linear(h, dout))

    def forward(self, x):
        return self.net(x)


class Standardizer:
    def fit(self, X):
        self.m, self.s = X.mean(0), X.std(0) + 1e-8
        return self

    def __call__(self, X):
        return (X - self.m) / self.s


def _train(model, loss_fn, X, epochs, lr, wd, seed, batch=None):
    torch.manual_seed(seed)
    opt = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=wd)
    X = torch.as_tensor(X, dtype=torch.float32)
    n = X.shape[0]
    for ep in range(epochs):
        perm = torch.randperm(n) if batch else torch.arange(n)
        for i in range(0, n, batch or n):
            idx = perm[i:i + (batch or n)]
            opt.zero_grad()
            loss_fn(model, idx).backward()
            opt.step()
    return model


class MeanModel:
    """yhat(x) = softmax(MLP(x)), trained with the soft-label cross-entropy
    (a proper scoring rule for E[y|x]; exact zeros in y are allowed)."""

    def __init__(self, epochs=300, lr=3e-3, wd=1e-4, seed=0, h=64):
        self.epochs, self.lr, self.wd, self.seed, self.h = epochs, lr, wd, seed, h

    def fit(self, X, Y):
        self.st = Standardizer().fit(X)
        Xt = torch.as_tensor(self.st(X), dtype=torch.float32)
        Yt = torch.as_tensor(Y, dtype=torch.float32)
        self.net = MLP(X.shape[1], Y.shape[1], self.h)
        n = X.shape[0]
        # hold out 15% for early stopping of the epoch count
        r = np.random.default_rng(self.seed)
        perm = r.permutation(n)
        nv = max(int(0.15 * n), 1)
        va, tr = perm[:nv], perm[nv:]

        torch.manual_seed(self.seed)
        opt = torch.optim.Adam(self.net.parameters(), lr=self.lr, weight_decay=self.wd)
        best, best_state, bad = 1e9, None, 0
        Xtr, Ytr = Xt[tr], Yt[tr]
        for ep in range(self.epochs):
            opt.zero_grad()
            l = -(Ytr * torch.log_softmax(self.net(Xtr), -1)).sum(-1).mean()
            l.backward()
            opt.step()
            if ep % 5 == 0:
                with torch.no_grad():
                    lv = -(Yt[va] * torch.log_softmax(self.net(Xt[va]), -1)).sum(-1).mean().item()
                if lv < best - 1e-5:
                    best, bad = lv, 0
                    best_state = {k: v.clone() for k, v in self.net.state_dict().items()}
                else:
                    bad += 1
                    if bad >= 12:
                        break
        self.net.load_state_dict(best_state)
        return self

    def predict(self, X):
        with torch.no_grad():
            lg = self.net(torch.as_tensor(self.st(X), dtype=torch.float32))
            p = torch.softmax(lg, -1).numpy().astype(np.float64)
        p = np.clip(p, 1e-12, None)
        return p / p.sum(-1, keepdims=True)


class LogScale:
    """s(x)=exp(g(x)) with g an MLP fitted by least squares on log-residual size; median-normalised."""

    def __init__(self, seed=0, epochs=200):
        self.seed, self.epochs = seed, epochs

    def fit(self, F, r):
        r = np.maximum(r, 1e-8)
        self.st = Standardizer().fit(F)
        Ft = torch.as_tensor(self.st(F), dtype=torch.float32)
        t = torch.as_tensor(np.log(r), dtype=torch.float32)
        self.net = MLP(F.shape[1], 1, 32)
        _train(self.net, lambda m, idx: ((m(Ft)[:, 0] - t) ** 2).mean(), Ft, self.epochs, 3e-3, 1e-3, self.seed)
        self.shift = float(np.median(self.raw(F)))
        return self

    def raw(self, F):
        with torch.no_grad():
            return self.net(torch.as_tensor(self.st(F), dtype=torch.float32))[:, 0].numpy()

    def __call__(self, F):
        s = np.exp(np.clip(self.raw(F) - self.shift, -3, 3))
        return s


# ---- Dirichlet / logistic-normal working models for the density scores --------------
def dirichlet_logpdf_L(y, a):
    return gammaln(a.sum(-1)) - gammaln(a).sum(-1) + ((a - 1) * np.log(y)).sum(-1)


class DirichletModel:
    """Dir(phi * yhat); phi global (MLE on proper-train) or phi(x) = phi*exp(-g(x)) (het)."""

    def __init__(self, het=False, seed=0):
        self.het, self.seed = het, seed

    def fit(self, yhat, y, feats=None, scale=None):
        ly = np.log(y)
        self.scale = scale if (self.het and scale is not None) else None
        sc = self.scale(feats) if self.scale is not None else np.ones(len(y))
        lo, hi = -2.0, 9.0
        for _ in range(60):  # golden-ish search on log phi (concave log-lik in phi)
            m1, m2 = lo + (hi - lo) / 3, hi - (hi - lo) / 3
            f = lambda lp: dirichlet_logpdf_L(y, np.exp(lp) / sc[:, None] ** 2 * yhat).sum()
            if f(m1) < f(m2):
                lo = m1
            else:
                hi = m2
        self.phi = float(np.exp((lo + hi) / 2))
        return self

    def alpha(self, yhat, feats=None):
        sc = self.scale(feats) if self.scale is not None else np.ones(len(yhat))
        return (self.phi / sc ** 2)[:, None] * yhat

    def logf_L(self, yhat, y, feats=None):
        return dirichlet_logpdf_L(y, self.alpha(yhat, feats))

    def logf_A(self, yhat, y, feats=None):
        return G.logdens_A_from_L(self.logf_L(yhat, y, feats), y)

    def sample(self, yhat1, M, rng, feats=None):
        a = self.alpha(yhat1[None], None if feats is None else feats[None])[0]
        g = np.maximum(rng.gamma(a, size=(M, len(a))), 1e-300)
        return G.closure(g)


class LNModel:
    """ILR-Gaussian centred at ilr(yhat) with covariance Sigma (constant) times s(x)^2 (het)."""

    def __init__(self, het=False, seed=0):
        self.het, self.seed = het, seed

    def fit(self, yhat, y, feats=None, scale=None):
        R = G.ilr(y) - G.ilr(yhat)
        self.scale = scale if (self.het and scale is not None) else None
        sc = self.scale(feats) if self.scale is not None else np.ones(len(y))
        Rn = R / sc[:, None]
        self.S = np.cov(Rn.T, bias=True) + 1e-9 * np.eye(R.shape[1])
        self.Sinv = np.linalg.inv(self.S)
        self.chol = np.linalg.cholesky(self.S)
        self.logdet = np.linalg.slogdet(self.S)[1]
        return self

    def logf_A(self, yhat, y, feats=None):
        d = y.shape[-1] - 1
        sc = self.scale(feats) if self.scale is not None else np.ones(len(y))
        R = (G.ilr(y) - G.ilr(yhat)) / sc[:, None]
        q = np.einsum("ij,jk,ik->i", R, self.Sinv, R)
        return -0.5 * q - 0.5 * self.logdet - d * np.log(sc) - 0.5 * d * np.log(2 * np.pi)

    def logf_L(self, yhat, y, feats=None):
        return G.logdens_L_from_A(self.logf_A(yhat, y, feats), y)

    def sample(self, yhat1, M, rng, feats=None):
        sc = self.scale(feats[None])[0] if self.scale is not None else 1.0
        e = rng.normal(size=(M, len(yhat1) - 1)) @ self.chol.T * sc
        return G.ilr_inv(G.ilr(yhat1[None]) + e)
