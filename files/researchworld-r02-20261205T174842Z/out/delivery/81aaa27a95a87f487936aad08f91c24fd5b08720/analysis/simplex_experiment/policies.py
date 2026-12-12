"""Finite calibration and count-only optimization (nominal levels are integer %)."""
from dataclasses import dataclass
from functools import lru_cache
import numpy as np
from .worlds import PI, W

BETAS = (80, 85, 88, 90, 92, 94, 96)
RADII = (0, 10, 30, 60, 100)
NS = (100, 225, 800)


def extremes(rho):
    return (1 - rho / 100) * PI[None, :] + (rho / 100) * np.eye(3)


def robust(face, rho):
    return (1 - rho / 100) * (face @ PI) + (rho / 100) * np.min(face, axis=-1)


@lru_cache(maxsize=512)
def requirements(d0, d1, d2, beta, rho):
    """Minimal feasible k1 for each k0,k2; integer arithmetic even on ties."""
    q = (100 - rho) * np.array([66, 30, 4])[None, :] + 100 * rho * np.eye(3, dtype='int64')
    k0 = np.arange(d0 + 1)[:, None]
    k2 = np.arange(d2 + 1)[None, :]
    dem = beta * 100 * d0 * d1 * d2
    required = np.zeros((d0 + 1, d2 + 1), dtype='int64')
    for q0, q1, q2 in q:
        rem = dem - q0 * d1 * d2 * k0 - q2 * d0 * d1 * k2
        den = q1 * d0 * d2
        lower = (rem + den - 1) // den if den else np.where(rem <= 0, 0, d1 + 1)
        np.maximum(required, lower, out=required)
    return required


def optimize(cost, beta, rho):
    """Exact additive minimizer on three lattices with nondecreasing costs.

    All k0,k2 examined, minimal feasible k1 suffices by monotonicity. Tie rule:
    earliest k0, then k2, then minimal feasible k1. At strict endpoint choose
    three minimal feasible ranks directly (proxy plateaus need not alter it).
    """
    ds = np.array([len(v)-1 for v in cost])
    if any(np.any(np.diff(v) < -1e-13) for v in cost):
        raise ValueError('nonmonotone burden proxy')
    if rho == 100:
        return (ds * beta + 99) // 100
    req = requirements(*ds, beta, rho)
    val = (W[0] * cost[0][:, None] + W[2] * cost[2][None, :]
           + W[1] * cost[1][np.minimum(req, ds[1])])
    val[req > ds[1]] = np.inf
    i, j = np.unravel_index(val.argmin(), val.shape)
    return np.array([i, req[i, j], j])


def ratios_to_ranks(n, quota, den):
    return ((n+1) * np.asarray(quota) + np.asarray(den)-1) // np.asarray(den)


def threshold(scores, k):
    return -np.inf if k == 0 else (np.inf if k == len(scores)+1 else scores[k-1])


def tune_thresholds(sorted_y, d):
    """Tune-only left empirical quantiles, with exact empty/full endpoints."""
    k = ratios_to_ranks(len(sorted_y)-1, np.arange(1, d), d)
    return np.r_[-np.inf, sorted_y[k-1], np.inf]


def fraction(sorted_probe, thresholds):
    return np.searchsorted(sorted_probe, thresholds, side='right') / len(sorted_probe)


def squash(s):
    return np.arctan(s) * (2 / np.pi)


def offsets(t):
    return np.where(np.isinf(t), np.sign(t)*2, squash(t))


def weighted_union(scores, beta, rho):
    """One sorted stream, all extreme likelihood ratios and candidate ∞ atoms."""
    n = np.array([len(s) for s in scores])
    pool = np.concatenate(scores)
    if rho == 100:
        return np.array([threshold(s, k) for s,k in zip(scores, ratios_to_ranks(n,beta,100))])
    if rho == 0:
        return np.full(3, threshold(np.sort(pool), int(ratios_to_ranks(len(pool),beta,100))))
    order = np.argsort(pool, kind='stable')
    gidx = np.repeat(np.arange(3), n)[order]
    # Exact integer scaling: multiply all likelihood ratios by 100*lcm(pi%).
    p = np.array([66, 30, 4], dtype='int64')
    scale = np.lcm.reduce(p)
    weights = (100-rho)*scale + rho*100*np.diag(scale//p)
    cums = weights[:, gidx].cumsum(axis=1)
    atoms = (weights @ n)[:, None] + weights
    target = (beta*atoms + 99)//100
    idx = np.stack([np.searchsorted(c, k, side='left') for c,k in zip(cums, target)])
    return np.r_[pool[order], np.inf][idx.max(axis=0)]


@dataclass
class Policy:
    method: str
    beta: int
    rho: int
    t: np.ndarray
    kind: str = 'density'
    offset: np.ndarray | None = None
    gate_t: np.ndarray | None = None
    quota: np.ndarray | None = None
    rank: np.ndarray | None = None
    tune_cost: np.ndarray | None = None


def tune_proxies(tune, probes, xweight, den):
    ts = [tune_thresholds(a, int(d)) for a, d in zip(tune, den)]
    costs = [sum(w * fraction(probe, t) for w, probe in zip(xweight, face))
             for t, face in zip(ts, probes)]
    return ts, costs


def gate_policy(beta, fit, tune_pairs, tune_probes, xweight, cal_scores, cal_x):
    # Positive split on each stage; choose with independent tuning size proxy.
    best = None
    for gate_error in (2.5, 5., 7.5):
        gate_beta = int((100-gate_error)*10)
        shape_beta = int((beta+gate_error)*10)
        cost = 0.
        for j, (ctx, score) in enumerate(tune_pairs):
            gt = threshold(np.sort(fit.aps[j,ctx]), (len(ctx)*gate_beta+999)//1000)
            st = threshold(np.sort(score), (len(score)*shape_beta+999)//1000)
            cost += W[j]*sum(w*fraction(pr,st) for z,(w,pr) in
                              enumerate(zip(xweight,tune_probes[j])) if fit.aps[j,z] <= gt)
        if best is None or cost < best[0]-1e-14:
            best = cost, gate_beta, shape_beta
    _, gb, sb = best
    gate_t = np.array([threshold(np.sort(fit.aps[j, x]), int(ratios_to_ranks(len(x),gb,1000)))
                       for j,x in enumerate(cal_x)])
    t = np.array([threshold(s,int(ratios_to_ranks(len(s),sb,1000))) for s in cal_scores])
    return Policy('two_stage',beta,-1,t,gate_t=gate_t,quota=np.array([gb/1000,sb/1000,np.nan]))


def policies(fit, tune_pairs, tune_probes, xweight, cal_scores, cal_tv, cal_x, ns, check=False):
    """No test or evaluation-probe input; tune face cutoffs once for all n."""
    tscore = [np.sort(t) for _,t in tune_pairs]
    tgrid, cgrid = tune_proxies(tscore,tune_probes,xweight,[100]*3)
    grid = { (b,r): optimize(cgrid,b,r)
             for b,r in ([(90,r) for r in RADII] + [(b,30) for b in BETAS]) }
    for n in ns:
        cal = [np.sort(s) for s in cal_scores[n]]
        counts = np.array([len(s) for s in cal])
        result = []
        tv = np.sort(np.concatenate(cal_tv[n]))
        for b in BETAS:
            qs = np.full(3, b)
            rk = ratios_to_ranks(counts,qs,100)
            strict = np.array([threshold(s,k) for s,k in zip(cal,rk)])
            pooled = weighted_union(cal,b,0)
            result += [Policy('pooled_density',b,-1,pooled),
                       Policy('pooled_tv',b,-1,np.full(3,threshold(tv,int(ratios_to_ranks(n,b,100)))),kind='tv'),
                       Policy('strict',b,-1,strict,quota=qs/100,rank=rk,
                              tune_cost=np.array([v[b] for v in cgrid]))]
            if check:
                assert np.array_equal(weighted_union(cal,b,100),strict)
        for (b,r),q in grid.items():
            rk = ratios_to_ranks(counts,q,100)
            result += [Policy('quota',b,r,np.array([threshold(s,k) for s,k in zip(cal,rk)]),
                              quota=q/100,rank=rk,tune_cost=np.array([c[k] for c,k in zip(cgrid,q)])),
                       Policy('weighted_raw',b,r,weighted_union(cal,b,r))]
            if r == 30:
                off = offsets(np.array([v[k] for v,k in zip(tgrid,q)]))
                adjusted = [squash(s)-shift for s,shift in zip(cal,off)]
                result.append(Policy('weighted_offset',b,r,weighted_union(adjusted,b,r),kind='offset',offset=off))
        result.append(gate_policy(90,fit,tune_pairs,tune_probes,xweight,cal,cal_x[n]))
        _, cn = tune_proxies(tscore,tune_probes,xweight,counts+1)
        rk = optimize(cn,90,30)
        rr = ratios_to_ranks(counts,grid[90,30],100)
        assert robust(rk/(counts+1),30) >= .9-1e-13
        assert robust(rr/(counts+1),30) >= .9-1e-13
        assert sum(v[k] for v,k in zip(cn,rk)) <= sum(v[k] for v,k in zip(cn,rr)) + 1e-13
        assert np.array_equal(optimize(cn,90,100),ratios_to_ranks(counts,90,100))
        result += [Policy('rank_lattice',90,30,np.array([threshold(s,k) for s,k in zip(cal,rk)]),
                          rank=rk,tune_cost=np.array([v[k] for v,k in zip(cn,rk)]))]
        yield n, counts, result
