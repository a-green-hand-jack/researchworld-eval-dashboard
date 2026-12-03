"""Item selection for the single-phase plug-in (arm S). Every rule uses the source models only.

  S1  stratified-random   one random item from each of n equal-size strata of source difficulty (core.stratified_s1)
  S2  D-optimal           greedy D-optimal items for the logistic recalibration features (predict.dopt_items), deterministic
  S3  learned subset      greedy forward selection that minimises the plug-in's squared error on a pseudo-extrapolation split of the
                          source set: items' features and the predictor are built from the weakest `cut` share of the source models,
                          the criterion is the mean over the strongest (1 - cut) share of (plug-in estimate - full-benchmark score)^2.
                          Deterministic given (source matrix, cut); prefixes of one greedy path serve every n <= n_max.

The S3 criterion uses a linear surrogate of the plug-in's predictor, y_i ~ phi_i . beta with phi_i = [1, logit difficulty, top-k
singular directions] (item features of the weak models only) and a ridge penalty on the non-constant coordinates, because then the
effect of adding one candidate on every validation model's estimate has a closed form (rank-one update) and all N candidates are
scored at each step without sub-sampling.  The estimators that are finally evaluated (plug-in and cross-fit AIPW with the `auto`
predictor, fitted on the whole source set) are the same as for random subsets.
"""
import numpy as np
from .predict import item_features

CUTS = (0.60, 0.67, 0.75)       # pseudo-extrapolation cuts: the weakest `cut` share of source models is the fit set
KFEAT = 5                       # singular directions in the surrogate
LAM = 1.0                       # ridge penalty of the surrogate on the non-constant coordinates


def greedy_s3(A, n_max, cut, kfeat=KFEAT, lam=LAM):
    """A: (Ms,N) source matrix. Returns the ordered list of n_max selected items (greedy forward path)."""
    Ms, N = A.shape
    order = np.argsort(A.mean(1), kind="stable")
    nf = int(round(cut * Ms)); nf = min(max(nf, 3), Ms - 3)
    F, V = order[:nf], order[nf:]
    Phi = item_features(A[F], kfeat)                                   # (N,p), from the weak models only
    p = Phi.shape[1]
    Yv = A[V].T.astype(np.float64)                                     # (N,|V|) validation outcomes (never used for features)
    theta = Yv.mean(0)
    Phisum = Phi.sum(0)
    pen = np.full(p, lam); pen[0] = 1e-3
    Minv = np.diag(1.0 / pen)
    b = np.zeros((p, len(V)))
    sy = np.zeros(len(V)); sphi = np.zeros(p)
    chosen = []; avail = np.ones(N, bool)
    for _ in range(min(n_max, N)):
        beta0 = Minv @ b                                               # (p,|V|)
        U = Phi @ Minv                                                 # (N,p): u_c = Minv phi_c (Minv symmetric)
        den = 1.0 + (U * Phi).sum(1)                                   # (N,)
        R = Yv - Phi @ beta0                                           # (N,|V|) residual of each candidate under the current fit
        Wv = Phisum[None] - sphi[None] - Phi                           # (N,p) summed features of the items left unobserved
        W0 = Wv @ beta0                                                # (N,|V|)
        wu = (Wv * U).sum(1)                                           # (N,)
        est = (sy[None] + Yv + W0 + (wu / den)[:, None] * R) / N       # (N,|V|) plug-in estimate if candidate c is added
        loss = ((est - theta[None]) ** 2).mean(1)
        loss[~avail] = np.inf
        c = int(np.argmin(loss))
        chosen.append(c); avail[c] = False
        u = U[c]; Minv = Minv - np.outer(u, u) / den[c]
        b = b + np.outer(Phi[c], Yv[c]); sy = sy + Yv[c]; sphi = sphi + Phi[c]
    return np.array(chosen)


# ---- the S3 criterion as a function of an arbitrary subset (used by the effort-matched control, scripts/20_run_s3_checks.py) ----
class Surrogate:
    """The pseudo-extrapolation criterion of greedy_s3 for a given subset: ridge fit of y ~ phi.beta on the n items, using the weakest
    `cut` share of the source models for the item features (as in greedy_s3), then the plug-in estimate for every validation model;
    criterion = mean over validation models of (estimate - full-benchmark score)^2."""
    def __init__(self, A, cut, kfeat=KFEAT, lam=LAM):
        Ms, N = A.shape
        order = np.argsort(A.mean(1), kind="stable")
        nf = int(round(cut * Ms)); nf = min(max(nf, 3), Ms - 3)
        F, V = order[:nf], order[nf:]
        self.Phi = item_features(A[F], kfeat)
        self.p = self.Phi.shape[1]; self.N = N
        self.Yv = A[V].T.astype(np.float32)                           # (N,|V|)
        self.theta = A[V].mean(1).astype(np.float64)
        self.Phisum = self.Phi.sum(0)
        self.pen = np.full(self.p, lam); self.pen[0] = 1e-3
        self.nval = len(V)

    def loss(self, idx):
        """idx (B,n) distinct item indices -> criterion (B,)"""
        PhiS = self.Phi[idx]                                           # (B,n,p) float64
        YS = self.Yv[idx]                                              # (B,n,|V|) float32
        PT = np.ascontiguousarray(PhiS.transpose(0, 2, 1))             # (B,p,n)
        G = PT @ PhiS + np.diag(self.pen)[None]
        rhs = (PT.astype(np.float32) @ YS).astype(np.float64)          # (B,p,|V|) (0/1 outcomes: float32 products are exact enough)
        beta = np.linalg.solve(G, rhs)                                 # (B,p,|V|)
        W = self.Phisum[None] - PhiS.sum(1)                            # (B,p)
        est = (YS.sum(1, dtype=np.float64) + np.einsum("bp,bpv->bv", W, beta)) / self.N
        return ((est - self.theta[None]) ** 2).mean(1)


def random_subsets(N, n, B, rng):
    """B uniform random n-subsets of range(N) (rows distinct): draw with replacement and redraw duplicates until none are left."""
    x = rng.integers(0, N, size=(B, n))
    while True:
        o = np.sort(x, axis=1)
        dup = np.zeros_like(x, bool); dup[:, 1:] = o[:, 1:] == o[:, :-1]
        if not dup.any():
            return o
        x = np.where(dup, rng.integers(0, N, size=x.shape), o)


def best_of_k(sur, n, K, rng, batch=256):
    """best (smallest criterion) of K uniform random n-subsets; returns (subset, criterion)."""
    best, bl = None, np.inf; done = 0
    while done < K:
        B = min(batch, K - done)
        idx = random_subsets(sur.N, n, B, rng)
        L = sur.loss(idx); j = int(np.argmin(L))
        if L[j] < bl: bl, best = float(L[j]), idx[j].copy()
        done += B
    return np.sort(best), bl


def n_candidates(N, n):
    """number of (partial) subsets the greedy path evaluates: N + (N-1) + ... + (N-n+1)"""
    return n * N - n * (n - 1) // 2
