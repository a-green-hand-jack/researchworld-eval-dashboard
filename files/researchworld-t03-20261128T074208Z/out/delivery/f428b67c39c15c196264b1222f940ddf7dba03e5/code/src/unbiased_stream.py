"""Streaming Covert & Lee unbiased KernelSHAP (same estimator and SE as shapreg.shapley_unbiased.ShapleyRegression, the sampling
and estimator lines are copied from it) that exposes the estimate and its SE after every batch, for three accumulators:
all batches, even batches (A) and odd batches (B) -- A/B are independent half-samples for the split-half certificate."""
import numpy as np
from shapreg import games, removal
from shapreg.shapley_unbiased import calculate_A, calculate_exact_result

class UnbiasedStream:
    def __init__(self, f, B, x, batch=32, seed=0):
        self.rng = np.random.RandomState(seed)
        self.game = games.PredictionGame(removal.MarginalExtension(B, f), x)
        d = self.d = self.game.players; self.batch = batch
        w = np.arange(1, d); w = 1 / (w * (d - w)); self.w = w / w.sum()
        self.null = self.game.null(); self.total = self.game.grand() - self.null
        self.A = calculate_A(d)
        self.acc = {k: dict(n=0, b=0.0, ss=0.0) for k in ("all", "A", "B")}; self.t = 0
    def _update(self, a, bs):
        n = a["n"] + len(bs); diff = bs - a["b"]
        a["b"] = a["b"] + diff.sum(0) / n
        diff2 = bs - a["b"]
        a["ss"] = a["ss"] + (diff[:, :, None] * diff2[:, None, :]).sum(0); a["n"] = n
    def step(self):
        """sample one batch of paired coalitions (2*batch coalition evaluations); return nothing."""
        d, bs = self.d, self.batch
        S = np.zeros((bs, d), dtype=bool)
        num = self.rng.choice(d - 1, size=bs, p=self.w) + 1
        for row, k in zip(S, num):
            row[self.rng.choice(d, size=k, replace=False)] = 1
        ge = self.game(S) - self.null; Sc = ~S; ce = self.game(Sc) - self.null
        b_sample = 0.5 * (S.astype(float).T * ge[None] + Sc.astype(float).T * ce[None]).T
        self._update(self.acc["all"], b_sample)
        self._update(self.acc["A" if self.t % 2 == 0 else "B"], b_sample)
        self.t += 1
    def estimate(self, which="all"):
        a = self.acc[which]
        if a["n"] < 2: return np.zeros(self.d), np.full(self.d, np.nan)
        v, s = calculate_exact_result(self.A, a["b"], self.total, a["ss"], a["n"])
        return v, s
