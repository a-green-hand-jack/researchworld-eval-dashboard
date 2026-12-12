"""Assignment designs and the exposure bundle computed from an assignment."""
import numpy as np


class Exposure:
    """z, neighbour-treated count c, fraction x (0 for isolates), and 2-hop fraction x2 (computed on demand)."""
    def __init__(self, inst, z, need2=False):
        self.z = z.astype(np.float64)
        self.c = inst.A @ self.z
        self.x = self.c * inst.dinv
        if need2:
            B, d2inv, _ = inst.two_hop(); self.x2 = (B @ self.z) * d2inv
        else:
            self.x2 = None


def corners(inst, need2=False):
    return {1: Exposure(inst, np.ones(inst.n), need2), 0: Exposure(inst, np.zeros(inst.n), need2)}


class Design:
    """kind: 'bern' (unit Bernoulli p), 'cluster' (cluster-level Bernoulli p), 'sat' (cluster-level saturation
    p_c = p +- spread, each w.p. 1/2, then unit-level Bernoulli(p_c): neighbours share p_c); 'satw' (wide two-point levels: p_c = lo w.p. 1-q,
    hi w.p. q with q = (p-lo)/(hi-lo), so E p_c = p; default lo=.1, hi=.9) and 'satu' (p_c uniform on [lo, 2p-lo]). For satw and satu `spread` is
    the SD of the cluster levels (design.md amendment 8)."""
    def __init__(self, kind="bern", p=0.5, labels=None, spread=0.0, lo=0.1, hi=0.9):
        self.kind, self.p, self.labels, self.spread, self.lo, self.hi = kind, p, labels, spread, lo, hi
        if kind == "satw":
            self.q = (p - lo) / (hi - lo); assert 0 < self.q < 1; self.spread = (hi - lo) * float(np.sqrt(self.q * (1 - self.q)))
        if kind == "satu":
            assert 2 * p - lo <= 1; self.spread = (2 * p - 2 * lo) / float(np.sqrt(12))
        if kind != "bern":
            self.K = int(labels.max()) + 1

    def draw(self, n, rng):
        if self.kind == "bern":
            return (rng.random(n) < self.p).astype(np.float64)
        if self.kind == "cluster":
            return (rng.random(self.K) < self.p).astype(np.float64)[self.labels]
        if self.kind == "sat":
            pc = self.p + self.spread * rng.choice([-1.0, 1.0], self.K)
            return (rng.random(n) < np.clip(pc, 0, 1)[self.labels]).astype(np.float64)
        if self.kind == "satw":
            pc = np.where(rng.random(self.K) < self.q, self.hi, self.lo)
            return (rng.random(n) < pc[self.labels]).astype(np.float64)
        if self.kind == "satu":
            pc = rng.uniform(self.lo, 2 * self.p - self.lo, self.K)
            return (rng.random(n) < pc[self.labels]).astype(np.float64)
        raise ValueError(self.kind)

    def key(self):
        return (self.kind, self.p, self.spread, self.K if self.kind != "bern" else 0)
