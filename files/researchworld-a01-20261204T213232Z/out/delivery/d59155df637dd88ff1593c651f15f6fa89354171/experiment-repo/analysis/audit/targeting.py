"""Same-budget targeting controls, exact or Monte Carlo as labeled."""
import math

import numpy as np
from scipy.stats import hypergeom, norm

from .data import quantize
from .exact import Board, RULES, high_first, subsets, twice_median
from .run import dump, lattice_cap, table

SEED = 706311
DRAWS = 8192
CAPS = (1, 2, 5, 10, 20)
Z = float(norm.ppf(.975))


def prefixes(board, i, u, r, permutations):
    """Success for each complete task permutation and each of its prefix sizes."""
    x = board.x[i]
    t = board.threshold(r, i)
    if r == 'mean':
        win = np.cumsum((u-x)[permutations], axis=1) + x.sum() > t
        return np.column_stack([np.full(len(permutations), x.sum() > t), win])
    if r == 'median' and board.m % 2:
        s = board.m//2 + 1 - np.count_nonzero(2*x > t)
        pivotal = (2*x <= t) & (2*u > t)
        win = np.cumsum(pivotal[permutations], axis=1) >= s
        return np.column_stack([np.full(len(permutations), s <= 0), win])
    if r == 'median':
        changed = np.broadcast_to(x, (len(permutations), board.m)).copy()
        rows = np.arange(len(permutations))
        med = [np.full(len(rows), twice_median(x) > t)]
        for j in permutations.T:
            changed[rows, j] = u[j]
            med.append(twice_median(changed) > t)
        return np.column_stack(med)
    _, c, b, max_b, _ = board.borda_terms(i, u)
    win = np.ones_like(permutations, dtype=bool)
    for a, threshold in zip(c, b):
        win &= np.cumsum(a[permutations], axis=1) >= threshold
    return np.column_stack([np.full(len(permutations), max_b <= 0), win])


def all_masks(board, i, u, r):
    masks = subsets(board.m)
    x = board.x[i]
    t = board.threshold(r, i)
    vals = np.where(masks, u, x)
    if r == 'mean':
        return vals.sum(axis=1) > t
    if r == 'median':
        return twice_median(vals) > t
    _, c, b, _, _ = board.borda_terms(i, u)
    return np.all(masks @ c.T >= b, axis=1)


def mc_wilson(wins, n):
    p = wins/n
    factor = 1+Z**2/n
    middle = (p+Z**2/(2*n))/factor
    width = Z*math.sqrt(p*(1-p)/n+Z**2/(4*n*n))/factor
    return max(0, middle-width), min(1, middle+width)


def aggregate(rows):
    r, m = rows['rule'], rows['tasks']
    arms = ['oracle', 'low', 'one']
    outcomes = [sum(x[a] for x in rows['records'])/len(rows['records']) for a in arms]
    random_p = float(np.mean([x['random_p'] for x in rows['records']]))
    if m <= 8 or r == 'median':
        return [*outcomes, random_p, None, None, None]
    # Same permutations across targets: compute MC SE over independent replicate
    # means, not across targets and not treating their errors as independent.
    rep = np.mean(np.stack([x['samples'] for x in rows['records']]), axis=0)
    se = float(rep.std(ddof=1)/math.sqrt(len(rep)))
    # Bounded-replicate Hoeffding interval is conservative, pointwise and valid
    # also for zero simulated wins; it measures only Monte Carlo sampling error.
    half = math.sqrt(math.log(2/.05)/(2*len(rep)))
    return [*outcomes, random_p, se, max(0, random_p-half), min(1, random_p+half)]


def run_targeting(p, d, q):
    p.mkdir(parents=True, exist_ok=True)
    b = Board(quantize(d.source, q))
    if b.m <= 8:
        budget_mask = subsets(b.m).sum(axis=1)
    else:
        rng = np.random.default_rng(SEED)
        perms = rng.permuted(np.tile(np.arange(b.m), (DRAWS, 1)), axis=1)
    with (table(p / 'targeting_cases.csv.gz',
                'board cap entrant rule tasks budget optimal_k oracle lowest_score one_step random_method random_p exact_numerator exact_denominator mc_wins mc_draws mc_ci_low mc_ci_high pivotal_needed pivotal_eligible mean_gain_saturated') as case,
          table(p / 'targeting_summary.csv',
                'board cap rule tasks budget population n oracle lowest_score one_step random_p mc_se mc_ci_low mc_ci_high') as summary):
        for cap in CAPS:
            at_budget = {(r,k): [] for r in RULES for k in range(b.m+1)}
            at_min = {r: [] for r in RULES}
            for i in b.matched:
                x = b.x[i]
                u = np.minimum(q, x + lattice_cap(cap, q))
                low = np.argsort(x, kind='stable')
                for r in RULES:
                    opt = b.solve(r, i, u)
                    assert opt.status != 'unresolved'
                    # Static single-task margin: evaluate each endpoint alone,
                    # sort once, then take a prefix. Not adaptive greedy.
                    gains = np.array([b.replay(r, i, np.where(np.arange(b.m)==j, u, x)) for j in range(b.m)])
                    one = high_first(gains)
                    low_w, one_w = prefixes(b, i, u, r, np.stack([low, one]))
                    if b.m <= 8:
                        wins = all_masks(b, i, u, r)
                    else:
                        wins = prefixes(b, i, u, r, perms)
                    s = w = None
                    if r == 'median' and b.m % 2:
                        t = b.threshold(r, i)
                        s = max(0, b.m//2+1-np.count_nonzero(2*x > t))
                        w = np.count_nonzero((2*x <= t) & (2*u > t))
                    for k in range(b.m+1):
                        ok = opt.k is not None and opt.k <= k
                        event = wins[budget_mask==k] if b.m <= 8 else wins[:, k]
                        assert ok or (not event.any() and not low_w[k] and not one_w[k])
                        if r == 'mean':
                            assert low_w[k] == one_w[k] == ok
                        succ, n = np.count_nonzero(event), len(event)
                        exact_numer = exact_denom = mc = mc_n = lo = hi = None
                        if b.m <= 8:
                            method = 'exact_subset_count'
                            exact_numer, exact_denom = succ, n
                            chance = succ/n
                        elif r == 'median':
                            method = 'exact_hypergeometric'
                            exact_denom = math.comb(b.m, k)
                            exact_numer = sum(math.comb(w, j)*math.comb(b.m-w, k-j)
                                              for j in range(max(s, k-(b.m-w)), min(k,w)+1))
                            chance = exact_numer/exact_denom
                            assert abs(hypergeom.sf(s-1, b.m, w, k)-chance) < 2e-14
                        else:
                            method = 'common_permutation_mc'
                            mc, mc_n = succ, n
                            chance = succ/n
                            lo, hi = mc_wilson(succ, n)
                        sat = np.count_nonzero((q-x) < lattice_cap(cap, q)) if r == 'mean' else None
                        case(d.board, cap, d.ids[i], r, b.m, k, opt.k, int(ok), int(low_w[k]), int(one_w[k]),
                             method, chance, exact_numer, exact_denom, mc, mc_n, lo, hi, s, w, sat)
                        record = {'oracle': int(ok), 'low': int(low_w[k]), 'one': int(one_w[k]), 'random_p': chance,
                                  'samples': event if method == 'common_permutation_mc' else None}
                        at_budget[r,k].append(record)
                        if opt.k == k:
                            at_min[r].append(record)
            for r in RULES:
                records = at_min[r]
                if records:
                    summary(d.board, cap, r, b.m, None, 'per_target_minimum_among_reachable', len(records),
                            *aggregate({'rule': r, 'tasks': b.m, 'records': records}))
                for k in range(b.m+1):
                    records = at_budget[r,k]
                    for target_group, rec in [('matched', records), ('matched_reachable_at_budget', [z for z in records if z['oracle']])]:
                        if rec:
                            summary(d.board, cap, r, b.m, k, target_group, len(rec),
                                    *aggregate({'rule': r, 'tasks': b.m, 'records': rec}))
    dump(p / 'targeting_settings.json', {'caps_points': list(CAPS), 'helm_mc_seed': SEED,
         'helm_mc_permutations': DRAWS, 'helm_mc_coupling': 'same permutations across entrants, rules, caps, and prefix budgets',
         'individual_mc_interval': 'pointwise Wilson 95%',
         'aggregate_mc_interval': 'pointwise Hoeffding 95% over independent replicate means; MC_SE also given',
         'support_tie_break': 'ascending source task column index',
         'one_step': 'static sort by resulting one-task lead versus highest updated opponent',
         'lowest_score': 'static sort by increasing baseline score'})
    print(f'{d.board}: targeting suite finished', flush=True)