"""Primary metric (signed top-1 regret agreement), chance levels, margin, bootstrap, verdicts, scaling fits.

Definitions (Brief, rev. 3). For two attribution vectors a, b of one instance:
  j*      = argmax_j |a_j|
  regret  = (max|b| - |b_{j*}|) / max|b|                      (relative to b's top feature)
  agree_ab(eps) = [ regret <= eps  and  sign(a_{j*}) == sign(b_{j*}) ]
For R independent runs of one instance: P_i(eps) = mean over ordered pairs a != b of agree_ab  (this is the
symmetrised pair-agreement probability: each unordered pair counted in both orders).
Run-vs-reference: P_i^ref = mean over runs a of 0.5*(agree(a -> ref) + agree(ref -> a)).
"""
import numpy as np

EPS_GRID = (0.02, 0.05, 0.1, 0.2, 0.3)
THRESH_GRID = (0.90, 0.95, 0.99)
EPS0, THR0, LOW0 = 0.10, 0.95, 0.80


def _agree_matrix(Pa, Pb, eps):
    """Pa: (R, d) runs used for j*, Pb: (S, d) runs used as the other vector -> (R, S) bool."""
    js = np.abs(Pa).argmax(1)                                   # (R,)
    mb = np.abs(Pb).max(1)                                      # (S,)
    ab = np.abs(Pb)[:, js].T                                    # (R, S): |b_{j*_a}|
    with np.errstate(divide="ignore", invalid="ignore"):
        regret = np.where(mb[None, :] > 0, (mb[None, :] - ab) / mb[None, :], 0.0)
    sa = np.sign(Pa[np.arange(len(js)), js])[:, None]
    sb = np.sign(Pb[:, js]).T
    return regret, (sa == sb)


def pair_regret(phi):
    """phi (R, d) -> regret (R, R) of a's top feature in b, sign_match (R, R); diagonal excluded by caller."""
    return _agree_matrix(phi, phi, 0)


def instance_pair_agreement(phi, eps_list=EPS_GRID):
    """phi (R, d). Returns {eps: P_i} and the ||phi||2-regret secondary agreement at eps (same grid)."""
    R = len(phi)
    regret, smatch = pair_regret(phi)
    off = ~np.eye(R, dtype=bool)
    out = {e: float(((regret <= e + 1e-12) & smatch)[off].mean()) for e in eps_list}
    # secondary: regret scaled by ||b||2 instead of max|b|, same sign rule
    js = np.abs(phi).argmax(1); nb = np.linalg.norm(phi, axis=1)
    ab = np.abs(phi)[:, js].T; mb = np.abs(phi).max(1)
    reg2 = np.where(nb[None, :] > 0, (mb[None, :] - ab) / nb[None, :], 0.0)
    sec = {e: float(((reg2 <= e + 1e-12) & smatch)[off].mean()) for e in eps_list}
    return out, sec


def instance_chance(phi, eps_list=EPS_GRID):
    """Chance agreement for one instance's runs: (uniform j*, random sign) and within-vector permutation of a.
    uniform: j* ~ U{1..d}, sign matched with prob 1/2.  permuted: a's entries randomly permuted -> j* uniform,
    sign(a_j*) distributed as the sign of a random entry of a (exact, no Monte Carlo)."""
    R, d = phi.shape
    off = ~np.eye(R, dtype=bool)
    mb = np.abs(phi).max(1)                                         # (R,)
    with np.errstate(divide="ignore", invalid="ignore"):
        reg = np.where(mb[:, None] > 0, (mb[:, None] - np.abs(phi)) / mb[:, None], 0.0)   # (R_b, d): regret of feature j in b
    uni, perm = {}, {}
    pos = (phi > 0).mean(1); neg = (phi < 0).mean(1)               # sign distribution of each a
    for e in eps_list:
        ok = reg <= e + 1e-12                                       # (R_b, d)
        frac_ok = ok.mean(1)                                        # P_j[regret_b(j) <= eps]
        uni[e] = float((0.5 * frac_ok[None, :].repeat(R, 0))[off].mean())
        # permuted: sum_j (1/d) ok_b[j] * P(sign(a_random) == sign(b_j))
        sb_pos = (phi > 0); sb_neg = (phi < 0)                      # (R_b, d)
        match = (ok & sb_pos).mean(1)[None, :] * pos[:, None] + (ok & sb_neg).mean(1)[None, :] * neg[:, None]  # (R_a, R_b)
        perm[e] = float(match[off].mean())
    return uni, perm


def instance_vs_ref(phi, ref, eps_list=EPS_GRID):
    """phi (R, d), ref (d,) -> {eps: mean over runs of 0.5*(agree(run->ref)+agree(ref->run))}."""
    out = {}
    r1, s1 = _agree_matrix(phi, ref[None, :], 0)                   # run's j* in ref
    r2, s2 = _agree_matrix(ref[None, :], phi, 0)                   # ref's j* in run -> (1, R)
    for e in eps_list:
        a = ((r1[:, 0] <= e + 1e-12) & s1[:, 0]).astype(float)
        b = ((r2[0] <= e + 1e-12) & s2[0]).astype(float)
        out[e] = float(0.5 * (a.mean() + b.mean()))
    return out


def boot_ci(p, nboot=2000, seed=0, alpha=0.05):
    """Cluster bootstrap over instances (the unit): percentile CI of mean(p). Source of randomness: which instances
    were drawn. The runs/pairs within an instance are already averaged into p_i."""
    p = np.asarray(p, float); n = len(p)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(nboot, n))
    means = p[idx].mean(1)
    return float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2))


def wilson(p, n, z=1.959964):
    """Wilson interval for a proportion treated as p over n independent instances. For instance scores in [0,1] the
    Bernoulli variance is the largest possible for a given mean, so this is conservative (wider than the realised
    variance warrants); used as the no-model-of-the-spread check next to the bootstrap."""
    den = 1 + z * z / n; c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return float(c - h), float(c + h)


def verdict(lo, hi, thr=THR0, low=LOW0):
    if lo >= thr: return "sufficient"
    if hi < low: return "insufficient"
    return "undecided"


def n_to_decide(p, thr=THR0, low=LOW0, nmax=100000):
    """Number of instances at which a Wilson interval centred on the observed mean would decide (thr or low), assuming
    the observed mean holds. None if the mean sits so close to a threshold that it would not within nmax."""
    for n in np.unique(np.round(np.geomspace(20, nmax, 120)).astype(int)):
        lo, hi = wilson(float(p), int(n))
        if lo >= thr or hi < low: return int(n)
    return None


def fit_loglog(m, err2, nboot=2000, seed=0):
    """Fit log err2 = a + b log m by OLS over (m, err2) pairs; CI by bootstrapping the pairs' *instances* is done by
    the caller; here a plain OLS slope and a (m,err) bootstrap are returned for convenience."""
    x = np.log(np.asarray(m, float)); y = np.log(np.asarray(err2, float))
    b, a = np.polyfit(x, y, 1)
    return float(b), float(a)


# ---------------------------------------------------------------- additions (analysis phase)
def margin_rel(phi):  # the only margin definition in the code (an earlier ||phi||_2-normalised helper was deleted, never used)
    """Brief margin, relative to the top feature: (|phi|_(1) - |phi|_(2)) / |phi|_(1) for one vector (0 if phi == 0)."""
    a = np.sort(np.abs(phi))[::-1]
    return float((a[0] - a[1]) / a[0]) if a[0] > 0 else 0.0


def instance_secondary(phi, k=3):
    """phi (R, d) -> dict of secondary agreements averaged over ordered pairs of distinct runs:
    top1 (same argmax |phi|: the plain identity flip rate is 1 - top1), topk Jaccard of the top-k |phi| sets,
    sign (fraction of features with equal sign), cosine, rel_l2 (||a-b|| / ||(a+b)/2||)."""
    R, d = phi.shape; off = ~np.eye(R, dtype=bool)
    top1 = np.abs(phi).argmax(1); t1 = (top1[:, None] == top1[None, :])[off].mean()
    kk = min(k, d); idx = np.argsort(-np.abs(phi), 1)[:, :kk]
    sets = np.zeros((R, d), bool); np.put_along_axis(sets, idx, True, 1)
    inter = (sets[:, None, :] & sets[None, :, :]).sum(2); uni = (sets[:, None, :] | sets[None, :, :]).sum(2)
    jac = (inter / uni)[off].mean()
    sg = np.sign(phi); sign = (sg[:, None, :] == sg[None, :, :]).mean(2)[off].mean()
    nr = np.linalg.norm(phi, axis=1); dots = phi @ phi.T
    with np.errstate(divide="ignore", invalid="ignore"):
        cos = np.where((nr[:, None] * nr[None, :]) > 0, dots / (nr[:, None] * nr[None, :]), 1.0)[off].mean()
        sq = nr[:, None] ** 2 + nr[None, :] ** 2 - 2 * dots
        mid = 0.25 * (nr[:, None] ** 2 + nr[None, :] ** 2 + 2 * dots)
        rel = np.where(mid > 0, np.sqrt(np.maximum(sq, 0) / mid), 0.0)[off].mean()
    return dict(top1=float(t1), topk_jaccard=float(jac), sign_all=float(sign), cosine=float(cos), rel_l2=float(rel))


def run_variance(phi):
    """Unbiased across-run variance summed over features, for phi (R, d): sum_j var_k(phi_kj) (ddof = 1)."""
    return float(phi.var(0, ddof=1).sum())


def boot_ci_diff(p1, p2, nboot=2000, seed=0, alpha=0.05):
    """Paired cluster bootstrap over instances of mean(p1 - p2)."""
    return boot_ci(np.asarray(p1, float) - np.asarray(p2, float), nboot, seed, alpha)


def fit_slope_boot(x, V, nboot=2000, seed=0, alpha=0.05):
    """x (G,) log-budget grid; V (n_inst, G) per-instance variances at each grid point. OLS slope of log(mean_i V) on log x,
    with the CI from resampling instances (the same resample at every grid point)."""
    lx = np.log(np.asarray(x, float)); V = np.asarray(V, float); n = len(V)
    slope = lambda v: np.polyfit(lx, np.log(v), 1)[0]
    b = slope(V.mean(0)); rng = np.random.default_rng(seed)
    bs = np.array([slope(V[rng.integers(0, n, n)].mean(0)) for _ in range(nboot)])
    return float(b), float(np.quantile(bs, alpha / 2)), float(np.quantile(bs, 1 - alpha / 2))
