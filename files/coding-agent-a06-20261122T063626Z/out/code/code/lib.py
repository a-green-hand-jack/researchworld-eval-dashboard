"""Optimizers and reporting methods operating on a cached correctness matrix X[K, N] (K configs, N pool questions).
All optimizers see only a column-subset of X (the dev data) and return a config index in the grid."""
import numpy as np, glob, os, warnings
from scipy import stats

NI, ND = 6, 8
K = NI * ND
C0 = 1 * ND + 0          # (instruction 1, no demos): the "standard hand-written prompt"
Z95 = 1.959963984540054


# ---------------------------------------------------------------- data
def load_matrix(logit_dir="/work/results/logits", pool_csv="/work/results/pool.csv", max_chunks=None):
    """Return X [48, N] correctness, meta DataFrame, over the complete chunks only."""
    import pandas as pd
    meta = pd.read_csv(pool_csv)
    nch = 0
    for ch in range(6):
        if all(os.path.exists(f"{logit_dir}/c{ch}_i{i}_d{d}.npy") for i in range(NI) for d in range(ND)): nch += 1
        else: break
    if max_chunks: nch = min(nch, max_chunks)
    if nch == 0: raise RuntimeError("no complete chunk")
    N = 250 * nch; meta = meta.iloc[:N].reset_index(drop=True)
    X = np.zeros((K, N), dtype=np.float32)
    LG = np.zeros((K, N, 10), dtype=np.float32)
    for ch in range(nch):
        for i in range(NI):
            for d in range(ND):
                LG[i * ND + d, ch * 250:(ch + 1) * 250] = np.load(f"{logit_dir}/c{ch}_i{i}_d{d}.npy")
    nopt = meta.n_options.values; ans = meta.answer_index.values
    mask = np.arange(10)[None, :] < nopt[:, None]
    L = np.where(mask[None], LG, -1e30)
    X = (L.argmax(2) == ans[None, :]).astype(np.float32)
    return X, meta, LG


# ---------------------------------------------------------------- helpers
def wilson(k, n, z=Z95):
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return c - h, c + h

def argmax_rand(v, rng):
    m = v.max(); idx = np.flatnonzero(v >= m - 1e-12)
    return int(idx[0]) if len(idx) == 1 else int(rng.choice(idx))


# ---------------------------------------------------------------- optimizers
class RS:
    """Random search: B candidates drawn once (independent of data); full-dev evaluation; argmax."""
    name = "RS"
    def __init__(self, B, rng, Kgrid=K):
        self.B = B; self.cand = np.sort(rng.choice(Kgrid, size=B, replace=False))
    def __call__(self, Xd, rng):
        acc = Xd[self.cand].mean(1); c = self.cand[argmax_rand(acc, rng)]
        return int(c), self.cand


class CA:
    """Coordinate ascent over (instruction, demo-set); full-dev evaluation of every visited config."""
    name = "CA"
    def __init__(self, rng=None, max_rounds=4): self.max_rounds = max_rounds
    def __call__(self, Xd, rng):
        i, d = int(rng.integers(NI)), int(rng.integers(ND))
        visited = {i * ND + d}; acc = {}
        def ev(c):
            if c not in acc: acc[c] = Xd[c].mean()
            visited.add(c); return acc[c]
        for _ in range(self.max_rounds):
            old = (i, d)
            a = np.array([ev(ii * ND + d) for ii in range(NI)]); i = argmax_rand_keep(a, i, rng)
            a = np.array([ev(i * ND + dd) for dd in range(ND)]); d = argmax_rand_keep(a, d, rng)
            if (i, d) == old: break
        return i * ND + d, np.array(sorted(visited))

def argmax_rand_keep(a, cur, rng):
    """argmax with ties broken in favour of the current value, else uniformly."""
    m = a.max(); idx = np.flatnonzero(a >= m - 1e-12)
    return cur if cur in idx else int(rng.choice(idx))


class TPE:
    """MIPROv2-style loop over the cache: Optuna TPE over (instruction, demo-set), minibatch scoring,
    full-dev evaluation of the incumbent every 5 trials, output = best fully evaluated config."""
    name = "TPE"
    def __init__(self, T, rng=None, mb=35, full_every=5): self.T = T; self.mb = mb; self.full_every = full_every
    def __call__(self, Xd, rng):
        import optuna
        optuna.logging.set_verbosity(optuna.logging.CRITICAL)
        n = Xd.shape[1]; b = min(self.mb, n)
        sampler = optuna.samplers.TPESampler(seed=int(rng.integers(2**31 - 1)))
        study = optuna.create_study(direction="maximize", sampler=sampler)
        sums = {}; cnts = {}; full = {}; visited = set()
        for t in range(1, self.T + 1):
            tr = study.ask()
            i = tr.suggest_int("i", 0, NI - 1); d = tr.suggest_int("d", 0, ND - 1); c = i * ND + d
            idx = rng.choice(n, size=b, replace=False) if b < n else np.arange(n)
            s = float(Xd[c, idx].mean()); study.tell(tr, s)
            sums[c] = sums.get(c, 0.0) + s; cnts[c] = cnts.get(c, 0) + 1; visited.add(c)
            if t % self.full_every == 0:
                best = max(sums, key=lambda k: (sums[k] / cnts[k], rng.random()))
                if best not in full: full[best] = float(Xd[best].mean())
        fa = np.array(list(full.values())); fk = np.array(list(full.keys()))
        c = int(fk[argmax_rand(fa, rng)])
        return c, np.array(sorted(visited))


def make_opt(kind, param, rng):
    if kind == "RS": return RS(param, rng)
    if kind == "CA": return CA()
    if kind == "TPE": return TPE(param)
    raise ValueError(kind)


# ---------------------------------------------------------------- reporting methods
def mt_quantile(Xv, n, rng, B=1000, two_sided=True, center=None):
    """Gaussian-multiplier bootstrap quantile (0.95) of max_c |t*_c| (or max_c t*_c). Xv: [V,n] dev data of the family."""
    p = Xv.mean(1); pt = (n * p + 2) / (n + 4); s = np.sqrt(pt * (1 - pt) / n)
    Z = Xv - p[:, None]
    E = rng.standard_normal((n, B))
    T = (Z @ E) / (n * s[:, None])
    m = np.abs(T).max(0) if two_sided else T.max(0)
    return float(np.quantile(m, 0.95)), s


def report_naive(Xd, c):
    n = Xd.shape[1]; k = Xd[c].sum(); lo, hi = wilson(k, n)
    return k / n, lo, hi

def report_split(Xd, opt, rng, f=0.5):
    n = Xd.shape[1]; perm = rng.permutation(n); ns = int(round(n * (1 - f)))
    S, R = perm[:ns], perm[ns:]
    c, _ = opt(Xd[:, S], rng)
    k = Xd[c, R].sum(); lo, hi = wilson(k, len(R))
    return c, k / len(R), lo, hi

def report_cf(Xd, opt, rng, F=5):
    n = Xd.shape[1]; perm = rng.permutation(n); folds = np.array_split(perm, F); k = 0.0
    for f in folds:
        tr = np.setdiff1d(perm, f)
        c, _ = opt(Xd[:, tr], rng); k += Xd[c, f].sum()
    lo, hi = wilson(k, n)
    return k / n, lo, hi

def report_ob(Xd, opt, c_star, R, rng, Bb=100):
    n = Xd.shape[1]; errs = np.empty(Bb)
    for b in range(Bb):
        idx = rng.integers(0, n, size=n); Xb = Xd[:, idx]
        cb, _ = opt(Xb, rng)
        errs[b] = Xb[cb].mean() - Xd[cb].mean()
    est = R - errs.mean()
    lo, hi = R - np.quantile(errs, 0.975), R - np.quantile(errs, 0.025)
    return est, max(lo, 0.0), min(hi, 1.0)

def report_mt(Xd, c, V, rng, B=1000):
    n = Xd.shape[1]; V = np.union1d(V, [c]); q, _ = mt_quantile(Xd[V], n, rng, B)
    p = Xd[c].mean(); pt = (n * p + 2) / (n + 4); s = np.sqrt(pt * (1 - pt) / n)
    return p, max(p - q * s, 0.0), min(p + q * s, 1.0)

def claim_tests(Xd, c, b, V_visited, rng, alpha_z=1.6448536269514722):
    """Dev-data claims 'c beats baseline b'. Returns (naive, mt_visited, mt_grid). One-sided 5%."""
    n = Xd.shape[1]
    if c == b: return [False, False, False]      # the tuned config is the baseline itself: no claim
    d = Xd[c] - Xd[b]; m = d.mean(); sd = d.std(ddof=1)
    naive = (m > 0) if sd == 0 else (m / (sd / np.sqrt(n)) > alpha_z)
    out = [bool(naive)]
    for V in (V_visited, np.arange(Xd.shape[0])):
        V = np.union1d(V, [c]); V = V[V != b]
        if len(V) == 0: out.append(False); continue
        D = Xd[V] - Xd[b][None, :]; mu = D.mean(1); sdv = D.std(1, ddof=1)
        s = np.sqrt((sdv ** 2 + 1.0 / n) / n)          # regularised se (avoids 0)
        Z = D - mu[:, None]; E = rng.standard_normal((n, 1000))
        T = (Z @ E) / (n * s[:, None]); q = np.quantile(T.max(0), 0.95)
        ic = int(np.flatnonzero(V == c)[0]); out.append(bool(mu[ic] - q * s[ic] > 0))
    return out


def claim_split(Xd, opt, b, rng, f=0.5):
    n = Xd.shape[1]; perm = rng.permutation(n); ns = int(round(n * (1 - f))); S, R = perm[:ns], perm[ns:]
    c, _ = opt(Xd[:, S], rng)
    d = Xd[c, R] - Xd[b, R]; m = d.mean(); sd = d.std(ddof=1)
    return bool((m > 0) if sd == 0 else (m / (sd / np.sqrt(len(R))) > 1.6448536269514722)), c


def report_eb(Xd, c, V):
    """Empirical-Bayes shrinkage of the winner's dev accuracy towards the mean over the candidate set V.
    Idiosyncratic noise eps_c = x_c - mean_{c' in V} x_c' (the shared question difficulty cancels in selection); normal prior on config effects.
    Returns (estimate, lo, hi); interval = estimate +- 1.96 sqrt(Var(Z)/n + lambda*s2_c) (common-component noise + posterior variance)."""
    n = Xd.shape[1]; V = np.union1d(V, [c]); B = len(V)
    if B < 3: return report_naive(Xd, c)
    Xv = Xd[V]; Z = Xv.mean(0); E = Xv - Z[None, :]
    s2 = E.var(1, ddof=1) / n                                  # noise variance of each config's idiosyncratic dev-mean
    th = Xv.mean(1); m = th.mean()
    tau2 = max(0.0, th.var(ddof=1) - B / (B - 1) * s2.mean())
    j = int(np.flatnonzero(V == c)[0]); lam = tau2 / (tau2 + s2[j]) if tau2 + s2[j] > 0 else 0.0
    est = m + lam * (th[j] - m)
    hw = Z95 * np.sqrt(Z.var(ddof=1) / n + lam * s2[j])
    return est, max(est - hw, 0.0), min(est + hw, 1.0)
