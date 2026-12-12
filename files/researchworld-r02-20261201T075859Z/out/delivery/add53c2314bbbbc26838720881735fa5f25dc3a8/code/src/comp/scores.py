"""Score families and the fitted context shared by all of them.

Every score is a function s(x, yhat, y); the conformal region is {y: s <= q}.
families: metric (L1, L2, Linf, Hel, KL), logratio (ILR/CLR-L2 = Aitchison, ILR-L1, ILR-Linf,
ALR-L2, ILR-Mahalanobis, standardised ILR box), density (Dirichlet / logistic-normal, with a stated
reference measure L=Lebesgue or A=Aitchison; optional dispersion model 'h'), modifiers
(_n dispersion-normalised, _m Mondrian on min(yhat) terciles).
"""
import numpy as np
from scipy.special import logsumexp
from . import geometry as G, volumes as V
from .models import MeanModel, LogScale, DirichletModel, LNModel

METRICS = ["L1", "L2", "Linf", "Hel", "KL"]
LOGRATIO = ["ilrL2", "ilrL1", "ilrLinf", "alrL2", "mahal", "box"]
DENSITY = ["dirL", "dirA", "lnL", "lnA", "dirL_h", "dirA_h", "lnL_h", "lnA_h"]
MODIFIED = ["L2_n", "ilrL2_n", "L2_m", "ilrL2_m"]
ALL = METRICS + LOGRATIO + DENSITY + MODIFIED
JAV = ["jav_ws", "jav_inner"]  # Javanmardi et al. (NeurIPS 2024) scores not covered by the families above:
# ordinal-ground-metric Wasserstein-1 (their `wasserstein_distance([0..K-1], [0..K-1], yhat, y)`) and 1 - <yhat, y>.
# Their TV = L1/2, KL(y||yhat) and relative-likelihood second-order score (level sets of the Dirichlet density = dirL) are already in ALL.
EXTRA = ["mahal_n", "L2_gcc", "ilrL2_gcc"]  # Dheur et al. style local ellipsoid in ILR coordinates (global ellipsoid = "mahal")


def family(name):
    if name in METRICS:
        return "metric"
    if name in LOGRATIO:
        return "logratio"
    if name in DENSITY:
        return "density"
    if name.endswith("_gcc") or name in JAV:
        return "external"
    return "modified"


def alr_matrix(D):
    """A (D-1,D-1) with z_alr = A z_ilr, alr_i = clr_i - clr_D."""
    return (np.eye(D)[:-1] - np.eye(D)[-1]) @ G.basis(D)


EXT_LADDER = dict(phis=(3.0, 1.0, 1 / 3, 1 / 10, 1 / 30, 1 / 100, 1 / 300, 10.0, 30.0, 100.0, 300.0, 1000.0, 3000.0),
                  floors=(1e-3, 0.3, 1.0))  # proposals for vertex/face-near centres (real data with exact zeros)


class Context:
    """Everything fitted on the proper-training split (predictor on part 1, auxiliary models on part 2)."""

    vol_ext = False  # True: extended importance-sampling ladder and MIS for near-boundary metric balls

    def __init__(self, D, eps=0.0, seed=0, featfn=None, vol_ext=False):
        self.D, self.eps, self.seed, self.vol_ext = D, eps, seed, vol_ext
        self.featfn = featfn or (lambda X, yh: X)

    def y_eps(self, y):
        return G.replace_zeros(y, self.eps)

    def fit(self, X, Y, frac_aux=0.4, mean_model=None, yhat_fn=None):
        n = len(X)
        r = np.random.default_rng(self.seed)
        p = r.permutation(n)
        na = int(frac_aux * n)
        i2, i1 = p[:na], p[na:]
        if yhat_fn is None:
            self.mean = mean_model or MeanModel(seed=self.seed)
            self.mean.fit(X[i1], Y[i1])
            self.predict = self.mean.predict
        else:  # external predictor (e.g. a trained network): no fitting
            self.predict = yhat_fn
        X2, Y2 = X[i2], Y[i2]
        yh2 = self.predict(X2)
        Ye2 = self.y_eps(Y2)
        self.F2 = self.featfn(X2, yh2)
        Rz = G.ilr(Ye2) - G.ilr(yh2)
        self.Sigma = np.cov(Rz.T, bias=True) + 1e-9 * np.eye(self.D - 1)
        self.Sinv = np.linalg.inv(self.Sigma)
        self.sdz = np.sqrt(np.diag(self.Sigma))
        # dispersion models (per residual type)
        self.scale_L2 = LogScale(self.seed).fit(self.F2, V.metric_dist("L2", yh2, Y2))
        self.scale_ilr = LogScale(self.seed).fit(self.F2, np.linalg.norm(Rz, axis=1))
        self.scale_mah = LogScale(self.seed).fit(self.F2, np.sqrt(np.einsum("ij,jk,ik->i", Rz, self.Sinv, Rz)))
        # density working models
        self.dir = DirichletModel(False, self.seed).fit(yh2, Ye2)
        self.dirh = DirichletModel(True, self.seed).fit(yh2, Ye2, self.F2, self.scale_mah)
        self.ln = LNModel(False, self.seed).fit(yh2, Ye2)
        self.lnh = LNModel(True, self.seed).fit(yh2, Ye2, self.F2, self.scale_mah)
        # Mondrian groups: terciles of min(yhat) on the aux split (data independent of calibration)
        self.mond_edges = np.quantile(yh2.min(1), [1 / 3, 2 / 3])
        self.ent_edges = np.quantile(G.entropy(yh2), [1 / 3, 2 / 3])
        # ILR geometry matrices
        self.A_alr = alr_matrix(self.D)
        self.L_mahal = np.linalg.cholesky(self.Sinv).T
        self.L_box = np.diag(1.0 / self.sdz)
        return self

    def gcc_features(self, yhat):
        """finite-dimensional function class of the Gibbs-Cherian-Candes conditional guarantee: intercept plus indicators of
        terciles of min(yhat) and of the entropy of yhat (edges from the auxiliary training split)."""
        g1 = np.searchsorted(self.mond_edges, yhat.min(1))
        g2 = np.searchsorted(self.ent_edges, G.entropy(yhat))
        return np.c_[np.ones(len(yhat)), g1 == 1, g1 == 2, g2 == 1, g2 == 2].astype(float)

    def groups(self, yhat):
        return np.searchsorted(self.mond_edges, yhat.min(1))

    # ---- model lookup for density scores -----------------------------------------
    def dens(self, name):
        base = name.split("_")[0]
        het = name.endswith("_h")
        mod = {"dir": self.dirh if het else self.dir, "ln": self.lnh if het else self.ln}[base[:-1]]
        return mod, base[-1]  # (model, measure 'L'/'A')

    # ---- scores ---------------------------------------------------------------------
    def center_spec(self, name):
        """(kind, params) for centre-based scores."""
        name = name[:-4] if name.endswith("_gcc") else name  # same score, different threshold rule
        if name in METRICS:
            return "metric", name, None
        base = name.split("_")[0]
        if name == "mahal_n":
            return "ilr", (self.L_mahal, 2), None
        if name == "L2_n" or name == "L2_m":
            return "metric", "L2", None
        if name in ("ilrL2_n", "ilrL2_m", "ilrL2"):
            return "ilr", (np.eye(self.D - 1), 2), None
        return {"ilrL1": ("ilr", (np.eye(self.D - 1), 1), None),
                "ilrLinf": ("ilr", (np.eye(self.D - 1), np.inf), None),
                "alrL2": ("ilr", (self.A_alr, 2), None),
                "mahal": ("ilr", (self.L_mahal, 2), None),
                "box": ("ilr", (self.L_box, np.inf), None)}[name]

    def scale(self, name, X, yhat):
        name = name[:-4] if name.endswith("_gcc") else name  # same score, different threshold rule
        if name == "L2_n":
            return self.scale_L2(self.featfn(X, yhat))
        if name == "ilrL2_n":
            return self.scale_ilr(self.featfn(X, yhat))
        if name == "mahal_n":
            return self.scale_mah(self.featfn(X, yhat))
        return np.ones(len(yhat))

    def score(self, name, X, yhat, y):
        name = name[:-4] if name.endswith("_gcc") else name  # same score, different threshold rule
        if name in JAV:
            return V.jav_score(name, yhat, y)
        if family(name) == "density":
            mod, meas = self.dens(name)
            F = self.featfn(X, yhat) if name.endswith("_h") else None
            ye = self.y_eps(y)
            lf = mod.logf_L(yhat, ye, F) if meas == "L" else mod.logf_A(yhat, ye, F)
            return -lf
        kind, par, _ = self.center_spec(name)
        if kind == "metric":
            d = V.metric_dist(par, yhat, y)
        else:
            L, p = par
            R = (G.ilr(self.y_eps(y)) - G.ilr(yhat)) @ L.T
            d = np.linalg.norm(R, ord=p, axis=1) if p != np.inf else np.abs(R).max(1)
        return d / self.scale(name, X, yhat)

    # ---- region volumes (rows aligned) ------------------------------------------------
    def logvol(self, name, X, yhat, q, rng, N=2000, M=4000):
        """q: per-row threshold. Returns dict(L=..,A=..) log volumes of {y: score<=q}."""
        name = name[:-4] if name.endswith("_gcc") else name  # same score, different threshold rule
        if name in JAV:  # convex regions, volumes by multiple importance sampling on the indicator
            B = len(yhat)
            outL, outA, outE, outAd = np.zeros(B), np.zeros(B), np.zeros(B), np.zeros(B)
            for b in range(B):
                ind = lambda Y, b=b: V.jav_score(name, yhat[b][None], Y) <= q[b]
                outL[b], outA[b], outE[b], outAd[b] = V.vol_region_mis(ind, np.clip(yhat[b], 1e-9, None) / np.clip(yhat[b], 1e-9, None).sum(),
                                                                       self.Sigma, self.dir.phi, rng, n=M // 10,
                                                                       **(EXT_LADDER if self.vol_ext else {}))
                if V.jav_touches_boundary(name, yhat[b], q[b]):
                    outA[b] = np.inf  # a region that reaches the boundary has infinite Aitchison measure
            return dict(L=outL, A=outA, ess=outE, Ad=outAd)
        if family(name) == "density":
            mod, meas = self.dens(name)
            het = name.endswith("_h")
            B = len(yhat)
            outL, outA, outE, outAd = np.zeros(B), np.zeros(B), np.zeros(B), np.zeros(B)
            for b in range(B):
                F = self.featfn(X[b:b + 1], yhat[b:b + 1]) if het else None
                Fb = None if F is None else F[0]
                sc = float(self.scale_mah(F)[0]) if het else 1.0
                yh = yhat[b]

                def ind(Y):
                    yb = np.repeat(yh[None], len(Y), 0)
                    Fm = None if F is None else np.repeat(F, len(Y), 0)
                    Ye = self.y_eps(Y)
                    lf = mod.logf_L(yb, Ye, Fm) if meas == "L" else mod.logf_A(yb, Ye, Fm)
                    return lf >= -q[b]

                def lfL(Y):
                    yb = np.repeat(yh[None], len(Y), 0)
                    Fm = None if F is None else np.repeat(F, len(Y), 0)
                    return mod.logf_L(yb, Y, Fm)
                own = (lambda m, yh=yh, Fb=Fb: mod.sample(yh, m, rng, Fb), lfL)
                outL[b], outA[b], outE[b], outAd[b] = V.vol_region_mis(ind, yh, self.Sigma * sc ** 2, self.dir.phi, rng,
                                                              n=M // 10, own=own, **(EXT_LADDER if self.vol_ext else {}))
                if meas == "L" and name.startswith("dir"):
                    if (mod.alpha(yhat[b:b + 1], None if F is None else F) < 1).any():
                        outA[b] = np.inf  # f_L -> infinity at a face: region reaches the boundary
            return dict(L=outL, A=outA, ess=outE, Ad=outAd)
        kind, par, _ = self.center_spec(name)
        r = q * self.scale(name, X, yhat)
        if kind == "metric":
            L, A, c, Ad = V.vol_metric(par, yhat, r, rng, N)
            if self.vol_ext:  # radial estimator breaks down for (near-)vertex centres: use MIS there
                nb = yhat.min(1) < 1e-3
                if nb.any():
                    L2, A2, c2, Ad2 = V.vol_metric_mis(par, yhat[nb], r[nb], rng)
                    L[nb], A[nb], c[nb], Ad[nb] = L2, A2, c2, Ad2
            return dict(L=L, A=A, clip=c, Ad=Ad)
        L, p = par
        Lv, Av, Adv = V.vol_ilr(L, p, yhat, r, rng, N, eps=self.eps)
        return dict(L=Lv, A=Av, Ad=Adv)
