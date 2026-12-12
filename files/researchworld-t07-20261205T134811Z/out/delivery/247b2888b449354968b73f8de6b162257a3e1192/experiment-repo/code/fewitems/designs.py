"""Item-selection designs. Each returns (idx, w): selected item indices and weights summing to 1 (Hajek weights)."""
import numpy as np
from sklearn.cluster import KMeans

DESIGNS = ["random", "strat", "anchor", "info", "latent", "uneq"]
DRAWS = {"random": 10, "strat": 10, "latent": 10, "uneq": 10, "anchor": 3, "info": 1}
# extrapolation has one split with few targets (8-43): its paired log-ratio is noisier per draw (dev pilot: SE 0.1 vs 0.03)
DRAWS_X = {"random": 40, "strat": 40, "latent": 40, "uneq": 40, "anchor": 3, "info": 1}


def draws_for(regime):
    return DRAWS_X if regime == "X" else DRAWS


class DesignCtx:
    """Source-derived quantities for the designs; built from source rows only."""

    def __init__(self, Xs, lf_model):
        self.N = Xs.shape[1]
        self.p = Xs.mean(0)
        self.order = np.argsort(self.p + 1e-6 * np.random.default_rng(0).random(self.N))
        Z = Xs.astype(np.float32) - Xs.mean(0, keepdims=True).astype(np.float32)
        r = min(16, Xs.shape[0] - 1)
        # item coordinates: top principal components of the source columns
        U, S, Vt = np.linalg.svd(Z, full_matrices=False)
        self.Zi = (Vt[:r].T * S[:r]).astype(np.float32)
        m = lf_model
        V = m.V.numpy(); b = m.b.numpy(); th = m.U.numpy()
        self.V = V
        sub = th[np.random.default_rng(1).choice(len(th), min(len(th), 60), replace=False)]
        pr = 1 / (1 + np.exp(-(sub @ V.T + b)))
        self.info = (pr * (1 - pr)).mean(0) * (V ** 2).sum(1)
        self.Zl = np.concatenate([V, b[:, None]], 1)
        self._anchor = {}
        self._lat = {}
        # unequal-probability design: per-item spread of the source residuals of the fitted model (sources only)
        Ps = 1 / (1 + np.exp(-(m.U.numpy() @ V.T + b)))
        s = np.sqrt(((Xs - Ps) ** 2).mean(0))
        self.pi_unif_mix = 0.5
        self.q = (1 - self.pi_unif_mix) / self.N + self.pi_unif_mix * s / s.sum()

    def anchor(self, n, seed):
        key = (n, seed)
        if key not in self._anchor:
            km = KMeans(n_clusters=n, n_init=1, max_iter=25, random_state=seed).fit(self.Zi)
            idx, w = [], []
            lab = km.labels_
            for c in range(n):
                mem = np.where(lab == c)[0]
                if len(mem) == 0:
                    continue
                dd = ((self.Zi[mem] - km.cluster_centers_[c]) ** 2).sum(1)
                idx.append(mem[np.argmin(dd)]); w.append(len(mem))
            idx = np.array(idx); w = np.array(w, float)
            self._anchor[key] = (idx, w / w.sum())
        return self._anchor[key]


def draw_design(name, ctx, n, rng, seed):
    N = ctx.N
    if name == "random":
        idx = rng.choice(N, n, replace=False)
        return np.sort(idx), np.full(n, 1.0 / n)
    if name == "strat":
        parts = np.array_split(ctx.order, n)
        idx = np.array([rng.choice(p) for p in parts])
        w = np.array([len(p) for p in parts], float)
        return idx, w / w.sum()
    if name == "uneq":
        # inclusion probability pi_j = n q_j (q: half uniform, half proportional to the source residual spread), capped at 1;
        # systematic PPS sampling in random order has exactly these inclusion probabilities and fixed size n;
        # weights are the Hajek-normalised 1/pi_j
        q = ctx.q.copy()
        for _ in range(20):
            q = np.minimum(q, 1.0 / n); q = q / q.sum()
            if q.max() * n <= 1 + 1e-9:
                break
        perm = rng.permutation(N)
        cum = np.cumsum(n * q[perm])
        pts = rng.random() + np.arange(n)
        sel = perm[np.minimum(np.searchsorted(cum, pts, side="right"), N - 1)]
        sel = np.unique(sel)
        assert len(sel) == n, (len(sel), n)
        o = np.argsort(sel); sel = sel[o]
        w = 1.0 / (n * q[sel])
        return sel, w / w.sum()
    if name == "anchor":
        return ctx.anchor(n, seed)
    if name == "info":
        idx = np.sort(np.argsort(-ctx.info)[:n])
        return idx, np.full(n, 1.0 / n)
    if name == "latent":
        H = max(2, min(10, n // 3))
        if H not in ctx._lat:
            ctx._lat[H] = KMeans(n_clusters=H, n_init=1, max_iter=20, random_state=0).fit(ctx.Zl).labels_
        lab = ctx._lat[H]
        sizes = np.bincount(lab, minlength=H)
        alloc = np.maximum(1, np.floor(sizes / N * n)).astype(int)
        while alloc.sum() < n:
            alloc[np.argmax(sizes / alloc)] += 1
        while alloc.sum() > n:
            j = np.argmax(alloc - sizes / N * n); alloc[j] -= 1
        idx, w = [], []
        for h in range(H):
            mem = np.where(lab == h)[0]
            a = min(alloc[h], len(mem))
            pick = rng.choice(mem, a, replace=False)
            idx += list(pick); w += [len(mem) / (N * a)] * a
        idx = np.array(idx); w = np.array(w)
        o = np.argsort(idx)
        return idx[o], w[o] / w.sum()
    raise ValueError(name)
