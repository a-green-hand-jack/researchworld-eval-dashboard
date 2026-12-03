"""World = (true graph, observed graph, clusters, baseline, direct effects) + interference forms.

mu_i(z) = alpha_i + delta_i z_i + gamma * s_i(z)          (non-equilibrium forms)
mu(z)   = (I - rho W*)^{-1} (alpha + delta * z)            (equilibrium form)
GATE tau = mean_i mu_i(1) - mu_i(0), computed exactly.  Y = mu(z) + eps, eps ~ N(0, sigma^2) redrawn per replication.
"""
import numpy as np
import scipy.sparse as sp
from . import graphs

FORMS = ["lin_frac", "lin_count", "concave", "threshold", "twohop", "equilib"]


def rownorm(A):
    d = np.asarray(A.sum(1)).ravel()
    return sp.diags(1.0 / np.maximum(d, 1)) @ A, d


def _sig(x): return 1 / (1 + np.exp(-x))


def s_concave(g): return (1 - np.exp(-3 * g)) / (1 - np.exp(-3))


def s_thresh(g):
    lo, hi = _sig(-5.0), _sig(5.0)
    return (_sig((g - 0.5) / 0.1) - lo) / (hi - lo)


class World:
    def __init__(self, spec):
        """spec keys: graph(kind,n,deg,...), seed, sigma, icc, het, adeg, edge_q, cluster_res, base_sd"""
        self.spec = spec
        gs = spec["graph"]
        rng = np.random.default_rng([spec["seed"], 1])
        kind = gs["kind"]
        if kind == "stanford": A = graphs.load_stanford()
        elif kind == "egofb": A = graphs.load_egofb()
        elif kind == "sbm": A = graphs.sbm(gs["n"], gs["deg"], gs.get("k", 20), gs.get("phi", 0.8), rng)
        elif kind == "er": A = graphs.er(gs["n"], gs["deg"], rng)
        elif kind == "ba": A = graphs.ba(gs["n"], gs["deg"], rng)
        elif kind == "ws": A = graphs.ws(gs["n"], gs["deg"], gs.get("p", 0.1), rng)
        else: raise ValueError(kind)
        if kind in ("sbm", "er", "ba", "ws"):
            A, _ = graphs.lcc(A)
        if gs.get("subsample"):  # random-walk-free: induced subgraph on a BFS ball is avoided; keep full graph
            raise NotImplementedError
        self.A = A.tocsr(); self.n = A.shape[0]
        self.gid = graphs.graph_id(self.A)
        q = spec.get("edge_q", 0.0)
        self.Aobs = graphs.perturb(self.A, q, np.random.default_rng([spec["seed"], 2])) if q > 0 else self.A
        # make sure no isolated nodes in observed graph break row-normalisation (isolated -> g=0, d=0 allowed)
        self.W, self.d = rownorm(self.A)
        self.Wo, self.do = rownorm(self.Aobs)
        self.W2 = None
        capf = spec.get("cluster_cap", 1 / 40)
        cap = max(2, int(round(capf * self.n)))
        key = f"{kind}_{graphs.graph_id(self.Aobs)}"
        self.clusters = graphs.louvain_capped(self.Aobs, cap, seed=0, key=key)
        self.nclus = int(self.clusters.max() + 1)
        # baseline
        r2 = np.random.default_rng([spec["seed"], 3])
        ld = np.log(np.maximum(self.d, 1)); ld = (ld - ld.mean()) / (ld.std() + 1e-12)
        self.ld_true = ld
        ldo = np.log(np.maximum(self.do, 1)); self.ld_obs = (ldo - ldo.mean()) / (ldo.std() + 1e-12)
        icc = spec.get("icc", 0.0); bsd = spec.get("base_sd", 1.0)
        # community effect uses Louvain clusters on the TRUE graph (homophily), cached
        lab_true = self.clusters if q == 0 else graphs.louvain_capped(self.A, cap, 0, key=f"{kind}_{self.gid}")
        part = spec.get("icc_partition", "design")   # "design": baseline communities = design clusters (default); "coarse": uncapped Louvain; "random": random groups
        if part == "coarse":
            lab_true = graphs.louvain(self.A, 0, 1.0, key=f"{kind}_{self.gid}")
        elif part == "random":
            lab_true = np.random.default_rng([spec["seed"], 4]).integers(0, int(lab_true.max() + 1), self.n)
        u = r2.normal(size=lab_true.max() + 1)[lab_true]
        e = r2.normal(size=self.n)
        self.alpha = bsd * (np.sqrt(icc) * u + np.sqrt(1 - icc) * e) + spec.get("adeg", 0.0) * ld
        self.delta0 = 1.0
        self.delta = self.delta0 * (1 + spec.get("het", 0.0) * ld)
        self.sigma = spec.get("sigma", 1.0)
        self._ones = np.ones(self.n); self._zeros = np.zeros(self.n)
        self.dbar = self.d.mean()

    # ---- exposures on the TRUE graph
    def _expo(self, z):
        g = self.W @ z
        return g

    def mu(self, z, form, r=1.0, rho=0.5):
        gam = r * self.delta0
        base = self.alpha + self.delta * z
        if form == "lin_frac": return base + gam * (self.W @ z)
        if form == "lin_count": return base + gam * (self.A @ z) / self.dbar
        if form == "concave": return base + gam * s_concave(self.W @ z)
        if form == "threshold": return base + gam * s_thresh(self.W @ z)
        if form == "twohop":
            g1 = self.W @ z; g2 = self.W @ g1
            return base + gam * (0.5 * g1 + 0.5 * g2)
        if form == "equilib":
            # solve x = rho W x + b by fixed-point iteration (rho<1, W row-stochastic)
            b = base; x = b.copy()
            for _ in range(2000):
                xn = rho * (self.W @ x) + b
                if np.max(np.abs(xn - x)) < 1e-11: x = xn; break
                x = xn
            return x
        raise ValueError(form)

    def tau(self, form, r=1.0, rho=0.5):
        return float(np.mean(self.mu(self._ones, form, r, rho) - self.mu(self._zeros, form, r, rho)))


def oracle_feature(form):
    """Feature that makes the regression exactly correctly specified (known response shape, unknown coefficients)."""
    return {"lin_frac": lambda g, c, g2: g, "lin_count": lambda g, c, g2: c, "concave": lambda g, c, g2: s_concave(g),
            "threshold": lambda g, c, g2: s_thresh(g), "twohop": lambda g, c, g2: 0.5 * g + 0.5 * g2}.get(form)
