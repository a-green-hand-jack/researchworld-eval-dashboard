"""Same-budget support-selection controls, exact or seeded Monte Carlo."""
import math
from collections import Counter

import numpy as np
from scipy.stats import hypergeom

from .run import MAIN_CAPS, additive, cohort, dump, jsonl_gz
from .solvers import Board, RULES, credits, descending, lattice, subsets, twice_median

SEED = 271828
DRAWS = 4096
Z975 = 1.959963984540054


def exact_probs(c, r):
    m = c.board.m
    s, masks = subsets(m)
    ks = masks.sum(axis=1)
    if r == 'mean':
        winning = c.x.sum() + masks @ (c.u - c.x) >= c.threshold(r)
    elif r == 'median':
        winning = twice_median(np.where(masks, c.u, c.x)) >= c.threshold(r)
    else:
        a, need, _, _ = c.margin
        winning = np.all(masks @ a.T >= need, axis=1)
    numer = np.bincount(ks[winning], minlength=m+1)
    denom = np.bincount(ks, minlength=m+1)
    return numer/denom, numer, denom


def prefixes(c, r, orders):
    """First winning prefix of each supplied order, with m+1 if never."""
    m = c.board.m
    if r == 'mean':
        need = c.threshold(r) - c.x.sum()
        if need <= 0:
            return np.zeros(len(orders), dtype=np.int64)
        cs = np.cumsum((c.u-c.x)[orders], axis=1)
        return 1+(cs < need).sum(axis=1)
    if r == 'median' and m % 2:
        t = (c.threshold(r)+1)//2
        need = m//2+1-np.count_nonzero(c.x >= t)
        if need <= 0:
            return np.zeros(len(orders), dtype=np.int64)
        cs = np.cumsum(((c.x < t) & (c.u >= t))[orders], axis=1)
        return 1+(cs < need).sum(axis=1)
    if r == 'borda':
        a, need, _, _ = c.margin
        k = np.zeros(len(orders), dtype=np.int64)
        for d, row in zip(need, a, strict=True):
            k = np.maximum(k, 1+(np.cumsum(row[orders], axis=1) < d).sum(axis=1))
        return k
    if len(orders) != 1:
        raise ValueError('use exact subsets for the even-median control')
    return np.array([next((k for k in range(m+1) if c.replay(r, orders[0, :k])), m+1)])


def one_step(c, r):
    if r == 'mean':
        return descending(c.u-c.x)
    if r == 'median':
        outcomes = np.tile(c.x, (len(c.x), 1))
        np.fill_diagonal(outcomes, c.u)
        return descending(twice_median(outcomes))
    b = c.board
    inc = credits(c.u, b.x)-credits(c.x, b.x)
    inc[c.p] = 0
    gains = inc.sum(axis=0)
    post = b.scores['borda'][:, None]-inc
    post[c.p] = -1
    return descending(gains - post.max(axis=0))


def wilson(num, n):
    p = num/n
    a = Z975**2/n
    mid = (p+a/2)/(1+a)
    rad = Z975*np.sqrt(p*(1-p)/n+a/(4*n))/(1+a)
    return np.maximum(0, mid-rad), np.minimum(1, mid+rad)


def interval_mean(draws, n_simulated, n_targets):
    # Common draws may correlate targets/rules. Independent units here are the
    # full permutations, not rows; Hoeffding also covers zero observed events.
    if not n_simulated:
        return None
    n = len(draws)
    p = draws.mean(axis=0)
    half = n_simulated/n_targets * math.sqrt(math.log(2/.05)/(2*n))
    return {'draws': n, 'mc_se': (draws.std(axis=0, ddof=1)/np.sqrt(n)).tolist(),
            'pointwise_hoeffding95_lo': np.maximum(0, p-half).tolist(),
            'pointwise_hoeffding95_hi': np.minimum(1, p+half).tolist()}


def control(c, r, a, orders):
    m = c.board.m
    budget = np.arange(m+1)
    reached = np.zeros(m+1, dtype=float)
    if a.status == 'unresolved':
        raise RuntimeError('targeting requires a certified optimum')
    if a.k is not None:
        reached[a.k:] = 1
    rank_h = np.argsort(c.x, kind='stable')
    rank_s = one_step(c, r)
    heuristics = {}
    for name, order in [('lowest_score', rank_h), ('one_step', rank_s)]:
        k = min(m+1, 0 if a.k == 0 else (m+1 if a.k is None else int(prefixes(c, r, order[None, :])[0])))
        assert a.k is None or k >= a.k
        if 0 < k <= m:
            assert c.replay(r, order[:k]) and not c.replay(r, order[:k-1])
        heuristics[name] = {'k': None if k == m+1 else k, 'support_order': order.tolist()}
    cases = {}
    if m <= 8:
        q, wins, draws = exact_probs(c, r)
        assert (np.flatnonzero(q > 0)[0] if np.any(q) else None) == a.k
        cases = {'method': 'enumeration', 'wins': wins.tolist(), 'denom_by_k': draws.tolist()}
        simulation = None
    elif a.k is None or a.k == 0:
        q, simulation = reached.copy(), None
        cases = {'method': 'deterministic'}
    elif r == 'median' and m % 2:
        t = (c.threshold(r)+1)//2
        need = m//2+1-np.count_nonzero(c.x >= t)
        w = np.count_nonzero((c.x < t) & (c.u >= t))
        q, simulation = hypergeom.sf(need-1, m, w, budget), None
        cases = {'method': 'hypergeometric', 'pivotal_required': int(need), 'pivotal_eligible': int(w)}
    elif r == 'mean' and np.all(c.u-c.x == (c.u-c.x)[0]):
        q, simulation = reached.copy(), None
        cases = {'method': 'equal_task_gains'}
    else:
        k = prefixes(c, r, orders)
        assert k.min() >= a.k and k.max() <= m
        simulation = k[:, None] <= budget
        wins = simulation.sum(axis=0)
        q = simulation.mean(axis=0)
        lo, hi = wilson(wins, len(orders))
        cases = {'method': 'monte_carlo', 'draws': len(orders), 'wins': wins.tolist(),
                 'pointwise_wilson95_lo': lo.tolist(), 'pointwise_wilson95_hi': hi.tolist()}
    assert q[-1] == reached[-1] and q[0] == reached[0] and np.all(q <= reached)
    return {'optimum': a.record(), 'random': {'rate': q.tolist(), **cases}, 'heuristics': heuristics}, simulation


def targeting(src, out):
    b = Board(lattice(src.shown))
    matched = cohort(b)
    rng = np.random.default_rng(SEED)
    orders = np.stack([rng.permutation(b.m) for _ in range(DRAWS)]) if b.m > 8 else None
    caps = {}
    with jsonl_gz(out / f'{src.name}-targeting-cases.jsonl.gz') as write:
        for cap in MAIN_CAPS:
            board_records = {r: [] for r in RULES}
            sims = {r: [] for r in RULES}
            for p in matched:
                p = int(p)
                c = b.case(p, additive(b.x[p], cap))
                for r in RULES:
                    doc, sim = control(c, r, c.solve(r), orders)
                    board_records[r].append(doc)
                    sims[r].append(sim)
                    write({'board': src.name, 'target': p, 'rule': r, 'cap': cap, **doc})
            caps[cap] = {}
            k = np.arange(b.m+1)
            for r in RULES:
                cases = board_records[r]
                nr = len(cases)
                record_count = lambda vals: [int(np.count_nonzero([v is not None and v <= q for v in vals])) for q in k]
                finite = [doc for doc in cases if doc['optimum']['k'] is not None]
                pred = {
                    'optimum_reach_count': record_count([doc['optimum']['k'] for doc in cases]),
                    'n': nr, 'n_feasible': len(finite), 'heuristic_reach_count': {}, 'heuristic_exact_optimum_count': {},
                    'mean_random_rate': np.mean([doc['random']['rate'] for doc in cases], axis=0).tolist(),
                    'random_method_counts': dict(Counter(doc['random']['method'] for doc in cases)),
                    'mean_random_rate_at_own_optimum_feasible': float(np.mean([doc['random']['rate'][doc['optimum']['k']] for doc in finite])) if finite else None,
                }
                random_methods = sims[r]
                if any(a is not None for a in random_methods):
                    n_mc = sum(a is not None for a in random_methods)
                    simulations = sum(a if a is not None else np.array(doc['random']['rate'])[None, :]
                                      for a, doc in zip(random_methods, cases, strict=True)) / nr
                    pred['mean_random_rate_uncertainty'] = interval_mean(simulations, n_mc, nr)
                    pieces = [a[:, doc['optimum']['k']] if a is not None else doc['random']['rate'][doc['optimum']['k']]
                              for a, doc in zip(random_methods, cases, strict=True) if doc['optimum']['k'] is not None]
                    combined = sum(pieces)/len(finite)
                    pred['mean_random_rate_at_own_optimum_uncertainty'] = interval_mean(combined, n_mc, len(finite))
                else:
                    pred['mean_random_rate_uncertainty'] = None
                    pred['mean_random_rate_at_own_optimum_uncertainty'] = None
                for h in ('lowest_score', 'one_step'):
                    pred['heuristic_reach_count'][h] = record_count([doc['heuristics'][h]['k'] for doc in cases])
                    pred['heuristic_exact_optimum_count'][h] = sum(doc['heuristics'][h]['k'] == doc['optimum']['k'] for doc in finite)
                if r == 'borda':
                    pred['borda_bounds'] = {
                        'lower_equal': sum(doc['optimum']['k'] == doc['optimum']['lower'] for doc in finite),
                        'lower_strict': sum(doc['optimum']['k'] > doc['optimum']['lower'] for doc in finite),
                        'static_no_bound': sum('static_upper' not in doc['optimum'] for doc in finite),
                        'static_strict': sum(doc['optimum'].get('static_upper', 0) > doc['optimum']['k'] for doc in finite),
                        'static_equal': sum(doc['optimum'].get('static_upper') == doc['optimum']['k'] for doc in finite),
                    }
                caps[cap][r] = pred
    dump(out / f'{src.name}-targeting-summary.json', {'board': src.name, 'seed': SEED,
         'n_draws_if_sampled': DRAWS, 'matched': matched.tolist(), 'caps': caps})
