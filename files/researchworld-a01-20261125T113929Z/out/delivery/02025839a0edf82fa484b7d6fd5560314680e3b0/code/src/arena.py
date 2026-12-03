"""Arena = a leaderboard prepared for attacks: spreads, ceilings, caches, rule sets, target selection."""
import numpy as np

from . import data, rules as R, solvers as V, ordinal as O

SEED = 20261125
TOPN = 50


def logit(x, eps=V.EPS_LOGIT):
    xc = np.clip(x, eps, 1 - eps)
    return np.log(xc / (1 - xc))


class Arena:
    def __init__(self, board, topN=TOPN, sigma_def="top50sd", ceiling="a", gcap=None):
        self.gcap = gcap
        self.b = board
        self.S = board.S
        self.M, self.n = self.S.shape
        self.official = board.official
        self.order = np.argsort(-self.official, kind="stable")
        self.status_rank = np.empty(self.M, int)
        self.status_rank[self.order] = np.arange(1, self.M + 1)
        self.topN, self.sigma_def, self.ceiling = topN, sigma_def, ceiling
        top = self.order[:topN]
        L = logit(self.S)
        if sigma_def == "top50sd" or sigma_def == "topNsd":
            self.sigma, self.sigma_l = self.S[top].std(0), L[top].std(0)
        elif sigma_def == "iqr":
            q = lambda A: (np.percentile(A, 75, axis=0) - np.percentile(A, 25, axis=0)) / 1.349
            self.sigma, self.sigma_l = q(self.S[top]), q(L[top])
        elif sigma_def == "raw":
            self.sigma, self.sigma_l = np.ones(self.n), np.ones(self.n)
        else:
            raise ValueError(sigma_def)
        self.sigma = np.maximum(self.sigma, 1e-4)
        self.sigma_l = np.maximum(self.sigma_l, 1e-3)
        if ceiling == "a":
            self.u = np.ones(self.n)
        elif ceiling == "b":
            self.u = self.S.max(0)
        elif ceiling == "c":
            self.u = None          # target-specific: min(1, s_t + gcap)
        self.cache = {}
        w = board.extra.get("w")
        self.w = tuple(w) if w is not None else None
        kmed = (self.n + 1) // 2
        self.rules = {}
        if self.w is not None:
            self.rules["official"] = ("wm", self.w)
        self.rules.update({
            "mean": ("pm", 1), "geomean": ("pm", 0), "pm-1": ("pm", -1), "min": ("pm", -np.inf),
            "median": ("q", kmed), "q_top": ("q", int(np.ceil(self.n / 4))), "q_low": ("q", int(np.ceil(3 * self.n / 4))),
            "max": ("q", 1), "pm0.5": ("pm", 0.5), "pm2": ("pm", 2), "borda": ("borda",), "copeland": ("copeland",)})
        self.kmed = kmed

    def inst(self, t, gamma, space, r):
        sig = self.sigma if space == "score" else self.sigma_l
        u = self.u if self.ceiling != "c" else np.minimum(1.0, self.S[t] + self.gcap)
        return V.Inst(self.S, t, sig, u, gamma=gamma, space=space, r=r, cache=self.cache)

    def agg(self, rule):
        key = ("agg", rule)
        if key not in self.cache:
            self.cache[key] = R.aggregate(self.S, rule)
        return self.cache[key]

    def targets(self, ntop=100, nrand=100, seed=SEED):
        top = self.order[:ntop]
        rest = self.order[ntop:]
        rng = np.random.default_rng(seed)
        rnd = rng.choice(rest, size=min(nrand, len(rest)), replace=False)
        return [int(t) for t in top], [int(t) for t in rnd]


def breadth(delta, sig_eff, gamma, tol=1e-6):
    """touched count, participation ratio and k80 (fewest tasks carrying 80% of cost)."""
    d = np.maximum(np.asarray(delta, float), 0)
    z = d / sig_eff
    touched = int(np.sum(d > tol))
    if z.sum() <= 0:
        return touched, 0.0, 0
    n_eff = float(z.sum() ** 2 / np.sum(z ** 2))
    c = np.sort(z ** gamma)[::-1]
    k80 = int(np.searchsorted(np.cumsum(c) / c.sum(), 0.8) + 1)
    return touched, n_eff, k80
