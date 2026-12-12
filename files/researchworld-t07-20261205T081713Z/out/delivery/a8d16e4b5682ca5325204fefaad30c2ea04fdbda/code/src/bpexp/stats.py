"""Family bootstrap, Holm correction and per-benchmark aggregation for the confirmatory results."""
import numpy as np
from . import data


def group_of(bench):
    return "openllm" if bench in data.OPENLLM else "helm"


class FamilyBootstrap:
    """Resamples base-model families jointly across the benchmarks of one group (they share the model universe).
    mean(r_b) of benchmark b under a resample = sum_t w_t r_t / sum_t w_t, w_t = multiplicity of t's family."""

    def __init__(self, fams_by_bench, B=10000, seed=0, by="family"):
        rng = np.random.default_rng(seed)
        self.B = B
        self.counts = {}
        self.fam_idx = {}
        for g in ("openllm", "helm"):
            bs = [b for b in fams_by_bench if group_of(b) == g]
            if not bs:
                continue
            if by == "family":
                labels = {b: np.asarray(fams_by_bench[b]) for b in bs}
            else:                                                    # plain target resampling: each model its own unit
                labels = {b: np.asarray([f"{b}#{i}" if g == "helm" or True else "" for i in range(len(fams_by_bench[b]))]) for b in bs}
                # plain resampling of targets of the same name jointly: use model names, supplied by caller via fams_by_bench
            uni = sorted({f for b in bs for f in labels[b]})
            pos = {f: i for i, f in enumerate(uni)}
            C = rng.multinomial(len(uni), np.full(len(uni), 1.0 / len(uni)), size=B).astype(np.float64)
            for b in bs:
                self.counts[b] = C[:, [pos[f] for f in labels[b]]]   # (B, Mt)

    def mean(self, bench, r):
        W = self.counts[bench]
        s = W.sum(1)
        out = np.full(self.B, np.nan)
        ok = s > 0
        out[ok] = (W[ok] @ r) / s[ok]
        return out


def holm(p):
    """Holm step-down adjusted p-values."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * p[i])
        adj[i] = min(1.0, run)
    return adj
