"""Common cap accounting; antithetic, package Kernel SHAP and fixed-m LeverageSHAP."""
from functools import lru_cache
from math import comb
from time import perf_counter, process_time
import warnings

import numpy as np
import shap
from numba import njit
from scipy.special import log_ndtr

from oracle import Game, MASK_BATCH, bits, design

PAIRS = (2, 8, 24)
METHODS = ('antithetic', 'kernel_default', 'kernel_wls', 'leverage_fixed')
PRECISION = 1e-12
ALPHA = .1  # one of the original experiments' alpha settings


def cap(d, p):
    return 2+2*(d-1)*p


def quantize(phi):
    return np.rint(np.asarray(phi) / PRECISION).astype(np.int64)


def reason(phi):
    q = quantize(phi)
    order = np.argsort(-np.abs(q), kind='stable')
    chosen = order[:3]
    # Encoded signed set with ternary sign (0 explicit). Membership is separate.
    v = np.sort(chosen)
    return tuple(3*v + np.sign(q[v]) + 1), tuple(v), order


def fraction(pred, pred_unsigned, target, target_unsigned, phi_exact, eps):
    selected = np.array(pred_unsigned)
    outs = np.setdiff1d(np.arange(len(phi_exact)), selected, assume_unique=True)
    mags = np.abs(phi_exact)
    within = mags[outs].max() - mags[selected].min() <= eps
    signs = np.array(pred) % 3-1
    valid = np.all((mags[selected] <= eps) | (signs == np.sign(quantize(phi_exact[selected]))))
    return bool(within and valid)


def antithetic(game, p, seed, reuse_endpoints=None):
    rng = np.random.default_rng(seed)
    d = game.d
    orders = np.stack([rng.permutation(d) for _ in range(p)])
    paths = np.stack((orders, orders[:, ::-1]), axis=1)
    cum = np.cumsum(1 << paths, axis=-1)
    mask_requests = np.r_[0, game.full, cum[:, :, :-1].reshape(-1)]
    values = game.evaluate(mask_requests, reuse_endpoints=reuse_endpoints)
    internal = values[2:].reshape(p, 2, d-1)
    out = np.empty((p, 2, d))
    seq = np.concatenate((np.full((p, 2, 1), values[0]), internal, np.full((p, 2, 1), values[1])), axis=-1)
    np.put_along_axis(out, paths, np.diff(seq, axis=-1), axis=-1)
    pair = out.mean(axis=1)
    return pair.mean(axis=0), pair, (values[0], values[1])


def gh_membership(phi, se, order):
    """Procedure 2/Alg. 4 normal/truncated tests, shared-draw marginal plug-in SEs.

    Treat magnitudes as observations, as in their retrospective implementation.
    Use log-survival for numerical stability, no auto-rejection on NaN, and test
    all (i in top-3, j outside) with the first outsider as truncation competitor.
    """
    q = quantize(phi)
    magnitude = np.abs(phi)
    i, j = order[:3], order[3:]
    a, b = magnitude[i, None], magnitude[None, j]
    var_i = np.maximum(se[i, None], PRECISION)**2
    var_j = np.maximum(se[None, j], PRECISION)**2
    # mu=a - vi/(vi+vj)*(a-b); compute centered quantities without cancellation.
    sd_diff = np.sqrt(var_i+var_j)
    num_stat = (a-b)/sd_diff
    lower = (magnitude[j[0]]-a)/(var_i/sd_diff) + num_stat
    # lower=mu for j=first outsider; max(mu, first outsider) otherwise.
    lower[:, 0] = 0.
    logp = log_ndtr(-num_stat) - log_ndtr(-np.maximum(lower, 0.))
    logp = np.where(np.abs(q[i, None]) > np.abs(q[None, j]), logp, 0.)
    maxlogp = float(logp.max())
    return maxlogp < np.log(ALPHA), float(np.exp(maxlogp))


def gate_scores(phi, pairs):
    signed, _, order = reason(phi)
    first = reason(pairs[:len(pairs)//2].mean(axis=0))[0]
    second = reason(pairs[len(pairs)//2:].mean(axis=0))[0]
    agree = signed == first == second
    se = pairs.std(axis=0, ddof=1) / np.sqrt(len(pairs))
    a3, a4 = np.abs(phi[order[2:4]])
    raw = max(0., min((a3-a4)/2, a3))
    standard = raw / max(PRECISION, se.max())
    ori = pairs[:, order[:3]] * np.sign(quantize(phi[order[:3]]))[None, :]
    other = pairs[:, order[3:]]
    pm = np.concatenate((ori, (ori[:, :, None]+other[:, None, :]).reshape(len(pairs), -1),
                          (ori[:, :, None]-other[:, None, :]).reshape(len(pairs), -1)), axis=1)
    stats = pm.mean(axis=0) / np.maximum(PRECISION, pm.std(axis=0, ddof=1) / np.sqrt(len(pairs)))
    contrast = float(stats.min())
    if np.abs(quantize(phi[order[2]])) == np.abs(quantize(phi[order[3]])):
        # A rounded boundary tie gives no strictly positive margin score.
        raw, standard, contrast = 0., 0., min(0., contrast)
    verified, p_max = gh_membership(phi, se, order)
    min_sign = float(stats[:3].min())
    return {'split_half': agree, 'raw_margin': raw, 'max_se': standard, 'contrast': contrast,
            'gh_membership': verified, 'gh_signed': verified and min_sign > 1.,
            'min_sign_se': min_sign, 'gh_max_p': p_max, 'coordinate_max_se': float(se.max())}


@lru_cache(maxsize=None)
def leverage_design(d, q):
    # Balanced integer quotas on PAIR orbits. Representative has |S|<d/2,
    # or represents a mid-layer pair by requiring the last bit to be present.
    layers = np.arange(1, d//2+1)
    orbit = np.array([comb(d, int(s)) // (2 if 2*s == d else 1) for s in layers], dtype=np.int64)
    # Each non-middle orbit class corresponds to TWO of the paper's equal-mass
    # size layers; the middle layer corresponds to one. Solve expected budget.
    target = min((q-2)//2, int(orbit.sum()))
    factor = np.where(2*layers == d, .5, 1.)
    a, b = 0., float(np.max(orbit / factor))
    for _ in range(60):
        c = (a+b)/2
        if (np.minimum(c*factor, orbit)).sum() < target:
            a = c
        else:
            b = c
    fractional = np.minimum(b*factor, orbit)
    ns = np.floor(fractional+1e-10).astype(np.int64)
    lack = target - ns.sum()
    assert lack >= 0
    order = np.argsort(-(fractional-ns), kind='stable')
    for i in order:
        if lack and ns[i] < orbit[i]:
            ns[i] += 1
            lack -= 1
    assert lack == 0 and ns.sum() == target
    w = np.array([1 / (2 * int(n) * s * (d-s)) if 2*s == d else 1 / (int(n) * s * (d-s))
                  for s, n in zip(layers, ns)])
    return layers, orbit, ns, w


@lru_cache(maxsize=None)
def binomial(d):
    return np.array([[comb(n, k) if k <= n else 0 for k in range(d+1)] for n in range(d+1)], dtype=np.int64)


@njit(cache=True, nogil=True)
def unrank(ranks, n, k, C):
    masks = np.zeros(len(ranks), dtype=np.int64)
    for i, rank in enumerate(ranks):
        have = k
        if have == 0:
            continue
        for j in range(n):
            next_count = C[n-j-1, have-1]
            if rank < next_count:
                masks[i] |= 1 << j
                have -= 1
                if have == 0:
                    break
            else:
                rank -= next_count
    return masks


def leverage_request(d, q, seed):
    layers, orbit, ns, w = leverage_design(d, q)
    r = np.random.default_rng(seed)
    masks = []
    full = (1 << d)-1
    for s, n, k in zip(layers, orbit, ns):
        indices = r.choice(n, k, replace=False)
        if 2*s != d:
            z = unrank(indices, d, s, binomial(d))
        else:
            z = unrank(indices, d-1, s-1, binomial(d)) | (1 << (d-1))
        masks.extend((z, full ^ z))
    return np.r_[0, full, *masks], np.repeat(w, 2*ns)


def leverage(game, q, seed):
    masks, w = leverage_request(game.d, q, seed)
    v = game.evaluate(masks)
    mat = design(masks[2:], game.d)
    sz = mat.sum(axis=1) / game.d
    xproj = mat - sz[:, None]
    y = v[2:] - v[0] - (v[1]-v[0])*sz
    root_w = np.sqrt(w)
    sol, _, rank, _ = np.linalg.lstsq(root_w[:, None] * xproj, root_w*y, rcond=None)
    return sol + (v[1]-v[0])/game.d, int(rank), (v[0], v[1])


def explain(f, x, bg, method, p, run_seed):
    start, cpu = perf_counter(), process_time()
    game = Game(f, x, bg)
    q = cap(game.d, p)
    z = {'booked_masks': q, 'endpoint_rows': 0, 'unique_masks': 0, 'predictor_rows': 0}
    pairs = None
    warn = ()
    phi = None
    try:
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            if method == 'antithetic':
                phi, pairs, edges = antithetic(game, p, run_seed)
                gate_start = perf_counter()
                z.update(gate_scores(phi, pairs))
                z['all_gates_ms'] = 1e3*(perf_counter()-gate_start)
                z['endpoint_ms'] = 1e3*game.endpoint_seconds
                z['active_fields'] = game.d
            elif method == 'leverage_fixed':
                phi, rank, edges = leverage(game, q, run_seed)
                z.update(design_rank=rank, active_fields=game.d)
            elif method in ('kernel_default', 'kernel_wls'):
                def callback(a):
                    game.rows += len(a)
                    if len(a) <= MASK_BATCH*len(bg):
                        return f(a)
                    batch = MASK_BATCH*len(bg)
                    return np.concatenate([f(a[i:i+batch]) for i in range(0, len(a), batch)])
                # v0.49.1 uses NumPy's legacy global RNG; each process runs
                # serially, and both regularizations get exactly the same draw.
                np.random.seed(run_seed % (2**32))
                ke = shap.KernelExplainer(callback, bg, link='identity')
                kw = {} if method == 'kernel_default' else {'l1_reg': False}
                phi = ke.shap_values(x.reshape(1, -1), nsamples=q-2, silent=True, **kw)[0]
                edges = (float(ke.fnull[0]), float(ke.fx[0]))
                game.unique = int(getattr(ke, 'nsamplesRun', 0))+2
                game.endpoint_rows = len(bg)+1
                z['active_fields'] = int(ke.M)
            else:
                raise ValueError(method)
        warn = tuple(sorted(set(f'{w.category.__name__}: {w.message}' for w in caught)))
        if not np.all(np.isfinite(phi)):
            raise FloatingPointError('nonfinite attribution')
        z['additivity_abs'] = float(abs(phi.sum() - (edges[1]-edges[0])))
        z['failure'] = ''
    except (ValueError, np.linalg.LinAlgError, FloatingPointError, RuntimeError) as e:
        phi, pairs = None, None
        z['failure'] = f'{type(e).__name__}: {e}'
    z.update(unique_masks=game.unique, predictor_rows=game.rows, endpoint_rows=game.endpoint_rows,
             unused_booked_masks=q-game.unique, reused_mask_requests=(q-game.unique if method == 'antithetic' else 0),
             wall_ms=1e3*(perf_counter()-start), cpu_ms=1e3*(process_time()-cpu), warnings=warn)
    return phi, pairs, z


def timed_double(f, x, bg, p, run_seeds, reuse):
    start = perf_counter()
    a, b = Game(f, x, bg), Game(f, x, bg)
    p1, _, edges = antithetic(a, p, run_seeds[0])
    p2, _, _ = antithetic(b, p, run_seeds[1], edges if reuse else None)
    agree = reason(p1)[0] == reason(p2)[0]
    booked = 2*cap(len(x), p)-2*reuse
    return booked, a.rows+b.rows, 1e3*(perf_counter()-start), agree
