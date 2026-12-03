"""Family-cluster bootstrap. Organisations are resampled once per replicate and the same weights are applied to every
benchmark (all 7 Open LLM matrices share one model pool); statistics are per-benchmark weighted means / ratios of
means averaged with equal weight over benchmarks."""
import numpy as np
import pandas as pd


class FamBoot:
    def __init__(self, families, B=2000, seed=0):
        self.fams = sorted(set(families))
        self.idx = {f: i for i, f in enumerate(self.fams)}
        rng = np.random.default_rng(seed)
        F = len(self.fams)
        self.C = rng.multinomial(F, np.ones(F) / F, size=B).astype(np.float64)  # (B,F) family counts
        self.B = B

    def W(self, fam_arr):
        return self.C[:, [self.idx[f] for f in fam_arr]]  # (B,M)

    def wmean_by_bench(self, df, col):
        """df has bench, family; returns array (B+1, nbench): row 0 = point estimate, rows 1.. = replicates."""
        out = []
        for b, g in df.groupby("bench", sort=True):
            v = g[col].values.astype(np.float64)
            W = self.W(g.family.values)
            sw = W.sum(1)
            rep = (W @ v) / np.maximum(sw, 1e-12)
            out.append(np.concatenate([[v.mean()], rep]))
        return np.stack(out, 1)

    @staticmethod
    def summarize(stat, benches=None):
        """stat (B+1,) -> estimate, 2.5, 97.5 percentiles over replicates."""
        return stat[0], np.nanpercentile(stat[1:], 2.5), np.nanpercentile(stat[1:], 97.5)
