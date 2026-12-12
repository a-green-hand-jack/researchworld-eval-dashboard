"""Selection-gap simulation library: search procedures, reporting methods, worlds (real matrix / synthetic).
All outcomes are 0/1 item x config matrices. Accuracies are on the 0-1 scale (multiply by 100 for pp)."""
import numpy as np
from scipy.special import ndtr, log_ndtr, ndtri

Z95 = 1.959963984540054
D_, I_, L_ = 5, 6, 3          # factor structure of the 90-config space: id = d*18 + i*3 + l

# ----------------------------------------------------------------------------- worlds
class RealWorld:
    """Population = pool P of N items with cached outcomes Y (N x K). S drawn w/o replacement."""
    def __init__(self, Y):
        self.Y = Y.astype(np.float32); self.N, self.K = Y.shape
        self.theta = self.Y.mean(0).astype(np.float64)
    def draw(self, n_total, rng):
        idx = rng.choice(self.N, n_total, replace=False)
        return self.Y[idx]

class SynthWorld:
    """Latent-threshold item-response world: Y_ij = 1[a_i + u_j + se*eps_ij > c], a_i,eps_ij ~ N(0,1), u_j ~ N(0,tau^2) fixed per world.
    se controls how correlated configs are across items (small se -> highly correlated). Infinite population, exact truth
    theta_j = Phi((u_j - c)/sqrt(1+se^2)); c set so that the mean accuracy is base_acc."""
    def __init__(self, K=90, base_acc=0.30, se=1.0, tau=0.2, seed=0):
        from scipy.stats import norm
        r = np.random.default_rng(seed); self.K = K; self.se = se
        self.u = r.normal(0, tau, K); self.u -= self.u.mean() if tau > 0 else 0
        self.c = norm.isf(base_acc) * np.sqrt(1 + se ** 2)
        self.theta = norm.cdf((self.u - self.c) / np.sqrt(1 + se ** 2)); self.N = np.inf
    def draw(self, n_total, rng):
        a = rng.standard_normal(n_total); e = rng.standard_normal((n_total, self.K))
        return (a[:, None] + self.u[None, :] + self.se * e > self.c).astype(np.float32)

class NullWorld(RealWorld):
    """Real matrix with config labels permuted independently within each item => configs exchangeable."""
    def __init__(self, Y, seed=0):
        r = np.random.default_rng(seed)
        Yp = np.take_along_axis(Y, np.argsort(r.random(Y.shape), axis=1), axis=1)
        super().__init__(Yp)

# ----------------------------------------------------------------------------- helpers
def argmax_tie(x, rng):
    c = np.flatnonzero(x >= x.max() - 1e-12)
    return c[0] if len(c) == 1 else c[rng.integers(len(c))]

def wilson(k, n, z=Z95):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h

# ----------------------------------------------------------------------------- procedures: A (n x m) -> index
def proc_grid(A, rng):
    return argmax_tie(A.mean(0), rng)

def proc_sh(A, rng):
    n, m = A.shape; surv = np.arange(m)
    for nn in (max(n // 4, 1), max(n // 2, 1)):
        acc = A[:nn][:, surv].mean(0); k = int(np.ceil(len(surv) / 2))
        if len(surv) > 1:
            order = np.argsort(-(acc + 1e-9 * rng.random(len(acc))), kind="stable")
            surv = surv[order[:k]]
    acc = A[:, surv].mean(0)
    return surv[argmax_tie(acc, rng)]

def proc_coord(A, rng):
    """coordinate ascent on the 5x6x3 factored space; A must have all 90 columns in canonical order."""
    acc = A.mean(0).reshape(D_, I_, L_)
    d, i, l = rng.integers(D_), rng.integers(I_), rng.integers(L_)
    for _ in range(2):
        d = argmax_tie(acc[:, i, l], rng); i = argmax_tie(acc[d, :, l], rng); l = argmax_tie(acc[d, i, :], rng)
    return d * 18 + i * 3 + l

PROCS = {"grid": proc_grid, "sh": proc_sh, "coord": proc_coord}

# ----------------------------------------------------------------------------- conditional (polyhedral) inference for argmax
def _tcdf(x, th, s, lo, hi):
    """CDF at x of N(th, s^2) truncated to [lo, hi] (stable in both tails)."""
    if x >= hi: return 1.0
    if x <= lo: return 0.0
    a, b, z = (lo - th) / s, (hi - th) / s, (x - th) / s
    if a + b > 0:   # mass on the upper side: survival-function form
        la, lz, lb = log_ndtr(-a), log_ndtr(-z), log_ndtr(-b)
        return (1 - np.exp(lz - la)) / (1 - np.exp(lb - la)) if lb < la else 0.5
    la, lz, lb = log_ndtr(a), log_ndtr(z), log_ndtr(b)
    return (1 - np.exp(la - lz)) * np.exp(lz - lb) / (1 - np.exp(la - lb)) if la < lb else 0.5

def cond_inference(X, Sig, j, alpha=0.05, c_proj=None, beta=0.005):
    """Inference on the argmax winner. Conditional on {X_j = max_k X_k} (polyhedral lemma, Lee et al. 2016; Andrews, Kitagawa
    & McCloskey 2024). X ~ N(theta, Sig); X_j | Z is truncated normal. Returns (lo, hi, median-unbiased estimate).
    If c_proj is given: hybrid version, additionally conditioning on |X_j - theta_j| <= c_proj*s (projection band of level
    1-beta, c_proj = max-t critical value) and testing at level (alpha-beta)/(1-beta); the CI is intersected with the band."""
    m = len(X); s = np.sqrt(Sig[j, j]); x = X[j]
    if m == 1 or s <= 0: return x - Z95 * s, x + Z95 * s, x
    c = Sig[:, j] / Sig[j, j]; k = np.arange(m) != j
    a = 1 - c[k]; Zk = (X - c * x)[k]; r = Zk / np.where(np.abs(a) < 1e-10, 1e-10, a)
    lo = r[a > 1e-10].max() if np.any(a > 1e-10) else -np.inf
    hi = r[a < -1e-10].min() if np.any(a < -1e-10) else np.inf
    lo = min(lo, x); hi = max(hi, x)       # numerical guard
    hyb = c_proj is not None
    al = (alpha - beta) / (1 - beta) if hyb else alpha
    def F(th):
        l, h = (max(lo, th - c_proj * s), min(hi, th + c_proj * s)) if hyb else (lo, hi)
        return _tcdf(x, th, s, l, h)
    def solve(q):   # theta s.t. F(theta) = q  (F is decreasing in theta)
        if hyb: L, U = x - c_proj * s, x + c_proj * s
        else:
            L, U = x - 40 * s, x + 40 * s
            if F(L) < q: return L
            if F(U) > q: return U
        for _ in range(50):
            M = 0.5 * (L + U)
            if F(M) > q: L = M
            else: U = M
        return 0.5 * (L + U)
    return solve(1 - al / 2), solve(al / 2), solve(0.5)

# ----------------------------------------------------------------------------- one replicate of all reporting methods
def replicate(world, n, cand, proc, rng, B=1000, h_list=(0.2, 0.5), extra_h=0.5, do_cond=True, light=False):
    """cand: array of config ids (the candidate set C). Returns dict of scalars/tuples."""
    n_ex = 0 if light else int(round(extra_h * n))
    Aall = world.draw(n + n_ex, rng)
    A = Aall[:n][:, cand]; Aex = Aall[n:][:, cand]; th = world.theta[cand]; m = len(cand)
    P = PROCS[proc] if isinstance(proc, str) else proc
    out = {}
    acc = A.mean(0); j = P(A, rng); p = acc[j]; se = np.sqrt(max(p * (1 - p), 1e-12) / n)
    out["truth"] = th[j]; out["m0"] = (p, p - Z95 * se, p + Z95 * se)
    # M1 holdout
    perm = rng.permutation(n)
    for h in h_list:
        nr = max(int(round(h * n)), 1); Q, R = perm[nr:], perm[:nr]
        jq = P(A[Q], rng); k = A[R, jq].sum(); lo, hi = wilson(k, nr)
        out[f"m1_{h}"] = (k / nr, lo, hi); out[f"m1_{h}_truth"] = th[jq]
    # M2 5-fold cross-fitting
    if not light:
        folds = np.array_split(perm, 5); hv = np.empty(n); jf = []
        pos = 0
        for f in folds:
            tr = np.setdiff1d(np.arange(n), f, assume_unique=True); jj = P(A[tr], rng); jf.append(jj)
            hv[pos:pos + len(f)] = A[f, jj]; pos += len(f)
        e = hv.mean(); sd = hv.std(ddof=1) / np.sqrt(n)
        out["m2"] = (e, e - Z95 * sd, e + Z95 * sd); out["m2_truth_proc"] = th[jf].mean()
    # bootstrap draws (shared by M3, M4)
    if light: B = 200
    bi = rng.integers(0, n, (B, n)); cnt = np.bincount((np.arange(B)[:, None] * n + bi).ravel(), minlength=B * n).reshape(B, n).astype(np.float32)  # (B, n) multinomial counts
    accb = cnt @ A / n                                                              # (B, m)
    # M3 optimism correction (B=200) -- re-run the procedure on each bootstrap sample
    B3 = 200; opt = np.empty(B3)
    if proc == "grid":
        tie = 1e-9 * rng.random((B3, m)); jb = np.argmax(accb[:B3] + tie, axis=1)
        opt = accb[np.arange(B3), jb] - acc[jb]
    else:
        for b in range(B3):
            idx = np.repeat(np.arange(n), cnt[b].astype(int)); jb_ = P(A[idx], rng)
            opt[b] = A[idx, jb_].mean() - acc[jb_]
    c3 = p - opt.mean(); out["m3"] = (c3, c3 - Z95 * se, c3 + Z95 * se)
    # M8 (post hoc, see RULE_CHANGES): empirical-Bayes shrinkage of the selected score toward the grand mean of the candidate set
    if m > 2:
        dev = A - A.mean(1, keepdims=True); v = dev.var(0, ddof=1) / n             # noise var of (X_j - Xbar) (plug-in)
        xc = acc - acc.mean(); tau2 = max(xc.var(ddof=1) - v.mean() * (1 + 0.0), 0.0)
        Bj = v[j] / (v[j] + tau2) if (v[j] + tau2) > 0 else 1.0
        e8 = p - Bj * xc[j]
        out["m8"] = (e8, e8 - Z95 * se, e8 + Z95 * se)      # point estimate shrunk, interval width = naive Wald (conservative)
    # M4 simultaneous max-t interval over candidate set
    sdb = accb.std(0, ddof=1); sdb = np.maximum(sdb, 0.5 / n)
    T = np.abs(accb - acc) / sdb; cq = np.quantile(T.max(1), 0.95)
    out["m4"] = (p, p - cq * sdb[j], p + cq * sdb[j]); out["m4_c"] = cq
    # M5 conditional inference (valid for pure argmax selection)
    if do_cond:
        Sig = np.cov(A.T, ddof=1).reshape(m, m) / n + 1e-10 * np.eye(m)
        a64 = acc.astype(np.float64)
        lo, hi, med = cond_inference(a64, Sig, j); out["m5c"] = (med, lo, hi)
        cp = np.quantile(T.max(1), 0.995)
        lo, hi, med = cond_inference(a64, Sig, j, c_proj=cp * sdb[j] / np.sqrt(Sig[j, j]))
        out["m5"] = (med, lo, hi)
    # M6 extra fresh items (selected on all n, evaluated on n_ex new items)
    if n_ex > 0:
        k = Aex[:, j].sum(); lo, hi = wilson(k, n_ex); out["m6"] = (k / n_ex, lo, hi)
    out["j"] = cand[j]
    return out

def run_cell(world, n, m, proc, R, seed, cand_fn=None, **kw):
    rng = np.random.default_rng(seed); recs = []
    for r in range(R):
        cand = cand_fn(rng) if cand_fn else np.sort(rng.choice(world.K, m, replace=False))
        recs.append(replicate(world, n, cand, proc, rng, **kw))
    return recs

def summarize(recs, key, truth_key="truth"):
    est = np.array([r[key][0] for r in recs]); lo = np.array([r[key][1] for r in recs]); hi = np.array([r[key][2] for r in recs])
    tr = np.array([r.get(truth_key if truth_key in r and key not in ("m6",) else "truth") for r in recs])
    if key.startswith("m1"): tr = np.array([r[key + "_truth"] for r in recs])
    if key == "m2": tr = np.array([r["truth"] for r in recs])
    err = est - tr; R = len(recs)
    return dict(bias=err.mean(), bias_se=err.std(ddof=1) / np.sqrt(R), rmse=np.sqrt((err ** 2).mean()),
                cover=((lo <= tr) & (tr <= hi)).mean(), width=(hi - lo).mean(), truth=tr.mean())

# ----------------------------------------------------------------------------- H4: conclusions drawn from reported scores
def claim_replicate(world, n, m, base, rng, B=1000):
    """Is the tuned config better than a fixed baseline config? Candidate set = m random configs != base."""
    others = np.setdiff1d(np.arange(world.K), [base]); cand = np.sort(rng.choice(others, m, replace=False))
    Aall = world.draw(n, rng); A = Aall[:, cand]; b = Aall[:, base]
    th = world.theta[cand]; out = {}
    acc = A.mean(0); j = argmax_tie(acc, rng)
    d = A[:, j] - b; z = d.mean() / max(d.std(ddof=1) / np.sqrt(n), 1e-9)
    out["true_diff"] = th[j] - world.theta[base]; out["rep_diff"] = d.mean(); out["claim_naive"] = z > 1.645
    # holdout h=0.5
    perm = rng.permutation(n); nr = n // 2; Q, R = perm[nr:], perm[:nr]
    jq = argmax_tie(A[Q].mean(0), rng); dr = A[R, jq] - b[R]
    out["true_diff_h"] = th[jq] - world.theta[base]
    out["claim_holdout"] = dr.mean() / max(dr.std(ddof=1) / np.sqrt(len(dr)), 1e-9) > 1.645
    out["rep_diff_h"] = dr.mean()
    # simultaneous one-sided max-t lower bound for all (p_j - p_base), j in C
    D = A - b[:, None]; md = D.mean(0)
    bi = rng.integers(0, n, (B, n)); cnt = np.bincount((np.arange(B)[:, None] * n + bi).ravel(), minlength=B * n).reshape(B, n).astype(np.float32)
    db = cnt @ D / n; sd = np.maximum(db.std(0, ddof=1), 0.5 / n)
    c = np.quantile(((db - md) / sd).max(1), 0.95)       # one-sided simultaneous
    out["claim_maxt"] = (md[j] - c * sd[j]) > 0
    return out

def compare_replicate(world, n, rng, mA=90, mB=5, mC=15):
    """Unequal-budget comparison (A: grid over mA configs, B: grid over mB) and equal-budget control (two disjoint random mC-sets)."""
    Aall = world.draw(n, rng); th = world.theta; out = {}
    perm_c = rng.permutation(world.K); CA = np.arange(world.K) if mA >= world.K else perm_c[:mA]
    CB = rng.choice(world.K, mB, replace=False)
    C1, C2 = perm_c[:mC], perm_c[mC:2 * mC]
    perm = rng.permutation(n); nr = n // 2; Q, R = perm[nr:], perm[:nr]
    for name, (Ca, Cb) in {"unequal": (CA, CB), "equal": (C1, C2)}.items():
        ja = Ca[argmax_tie(Aall[:, Ca].mean(0), rng)]; jb = Cb[argmax_tie(Aall[:, Cb].mean(0), rng)]
        out[name + "_rep"] = Aall[:, ja].mean() - Aall[:, jb].mean(); out[name + "_true"] = th[ja] - th[jb]
        jaq = Ca[argmax_tie(Aall[Q][:, Ca].mean(0), rng)]; jbq = Cb[argmax_tie(Aall[Q][:, Cb].mean(0), rng)]
        out[name + "_rep_h"] = Aall[R, jaq].mean() - Aall[R, jbq].mean(); out[name + "_true_h"] = th[jaq] - th[jbq]
    return out

def gauss_pred(world, n, m, rng, nC=300, nD=200):
    """Gaussian-approximation prediction of the mean selection gap (grid), using the world's population covariance and means
    (finite-population factor 1-n/N for real worlds)."""
    Y = world.Y if hasattr(world, "Y") else None
    fpc = 1 - n / world.N if np.isfinite(world.N) else 1.0
    gaps = []
    if Y is None: raise ValueError
    Sig_all = np.cov(Y.T.astype(np.float64)) * fpc / n
    for _ in range(nC):
        C = np.sort(rng.choice(world.K, m, replace=False)); S = Sig_all[np.ix_(C, C)] + 1e-12 * np.eye(m)
        L = np.linalg.cholesky(S); X = world.theta[C][None, :] + (L @ rng.standard_normal((m, nD))).T
        j = X.argmax(1); gaps.append((X[np.arange(nD), j] - world.theta[C][j]).mean())
    return float(np.mean(gaps))
