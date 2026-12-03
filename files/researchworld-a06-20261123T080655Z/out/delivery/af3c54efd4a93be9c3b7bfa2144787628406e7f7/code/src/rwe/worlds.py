"""Worlds: sources of search questions with known fresh-accuracy of every config in the menu."""
import numpy as np
from scipy import stats


def default_attrs(M):
    """Attributes (instruction, number of demos, format) of the first M configs of the menu (see menu.build_menu); used by
    adaptive optimisers to define neighbourhoods."""
    from .menu import build_menu
    cf = build_menu()[:M]
    a = np.array([[c["instr"], c["k"], 0 if c["fmt"] == "A" else 1] for c in cf])
    if len(a) < M:
        a = np.vstack([a, np.zeros((M - len(a), 3), int)])
    return a


class RealWorld:
    """Cached real outcome matrix. W: [N_W, M] working pool (search/report sets drawn from here), O: [N_O, M] oracle pool.
    theta = oracle accuracy of every config (noisy by SE ~ sqrt(p(1-p)/N_O))."""
    def __init__(self, YW, YO, cfg_names=None, qcat=None, attrs=None):
        self.YW, self.YO = YW.astype(np.float32), YO.astype(np.float32)
        self.M = YW.shape[1]
        self.theta = self.YO.mean(0).astype(np.float64)
        self.theta_se = np.sqrt(self.theta * (1 - self.theta) / YO.shape[0])
        self.names = cfg_names
        self.attrs = attrs if attrs is not None else default_attrs(YW.shape[1])

    def draw(self, n, rng, idx=None):
        if idx is None:
            idx = rng.choice(self.YW.shape[0], n, replace=False)
        return self.YW[idx]

    def permuted_null(self, rng):
        """All-configs-equal null: permute the config labels independently within each question (W and O)."""
        def perm(Y):
            Z = Y.copy()
            for i in range(Z.shape[0]):
                Z[i] = Z[i, rng.permutation(Z.shape[1])]
            return Z
        return RealWorld(perm(self.YW), perm(self.YO), attrs=self.attrs)


class SynthWorld:
    """Latent-threshold generator calibrated to a cached matrix: config c answers question i correctly iff
       L_ic = mu + a_i + b_c + sg*(sqrt(rho) g_{i,grp(c)} + sqrt(1-rho) e_ic) + sf*u_i.v_c + om*noise > 0,   (u_i ~ N(0,I_rank), |v_c| = 1)
    a_i ~ N(0, sa^2), b_c ~ N(0, tb^2), g,e ~ N(0,1) iid. om > 0 adds run-to-run evaluation noise (fresh per evaluation).
    theta_c = Phi((mu + b_c)/sqrt(sa^2+sg^2+om^2)) is exact, so there is no oracle noise."""
    def __init__(self, M=100, mu=-0.6, sa=1.5, tb=0.15, sg=0.5, rho=0.0, ngroups=10, om=0.0, seed=0, b=None, grp=None, sf=0.0, rank=3):
        r = np.random.default_rng(seed)
        self.M, self.mu, self.sa, self.tb, self.sg, self.rho, self.om = M, mu, sa, tb, sg, rho, om
        self.grp = np.arange(M) % ngroups if grp is None else np.asarray(grp)
        ngroups = int(self.grp.max()) + 1
        self.attrs = default_attrs(M)
        self.ng = ngroups
        self.b = r.normal(0, tb, M) if b is None else np.asarray(b)
        self.b[0] = 0.0 if b is None else self.b[0]   # config 0 is the default config c0 (b = 0)
        self.sf, self.rank = sf, rank
        V = r.standard_normal((M, rank)); self.V = V / np.linalg.norm(V, axis=1, keepdims=True)   # unit loadings: variance sf^2
        tot = np.sqrt(sa ** 2 + sg ** 2 + om ** 2 + sf ** 2)
        self.theta = stats.norm.cdf((mu + self.b) / tot)
        self.theta_se = np.zeros(M)

    def draw(self, n, rng, idx=None):
        a = rng.normal(0, self.sa, (n, 1))
        e = rng.standard_normal((n, self.M))
        g = rng.standard_normal((n, self.ng))[:, self.grp]
        gam = self.sg * (np.sqrt(self.rho) * g + np.sqrt(1 - self.rho) * e)
        L = self.mu + a + self.b[None, :] + gam
        if self.sf > 0:
            L = L + self.sf * (rng.standard_normal((n, self.rank)) @ self.V.T)     # low-rank question x config interaction
        if self.om > 0:
            L = L + self.om * rng.standard_normal((n, self.M))
        return (L > 0).astype(np.float32)


class NoisyRealWorld(RealWorld):
    """Evaluation-noise factor on the real matrix: every evaluation of (question, config) samples the answer letter from
    softmax(letter logits / T) (a pipeline with sampling noise) instead of taking the argmax. theta_c is the expected
    accuracy under sampling averaged over the oracle questions (no Bernoulli noise); theta_se is its question-sampling error.
    LW, LO: [N, M, 10] float16 letter logits (-inf for letters beyond the number of options); gold_W, gold_O: gold letter index."""
    def __init__(self, LW, LO, gold_W, gold_O, T=1.0, attrs=None):
        def gold_prob(L, g):
            Lf = L.astype(np.float64) / T
            Lf = Lf - Lf.max(2, keepdims=True)
            P = np.exp(Lf); P /= P.sum(2, keepdims=True)
            return P[np.arange(len(g)), :, g].astype(np.float32)          # [N, M]
        self.PW, self.PO = gold_prob(LW, gold_W), gold_prob(LO, gold_O)
        self.YW = self.PW; self.YO = self.PO                               # expected outcomes (not used for drawing)
        self.M = self.PW.shape[1]; self.names = None
        self.theta = self.PO.mean(0).astype(np.float64)
        self.theta_se = (self.PO.std(0, ddof=1) / np.sqrt(self.PO.shape[0])).astype(np.float64)
        self.attrs = attrs if attrs is not None else default_attrs(self.M)

    def draw(self, n, rng, idx=None):
        if idx is None:
            idx = rng.choice(self.PW.shape[0], n, replace=False)
        return (rng.random((len(idx), self.M)) < self.PW[idx]).astype(np.float32)
