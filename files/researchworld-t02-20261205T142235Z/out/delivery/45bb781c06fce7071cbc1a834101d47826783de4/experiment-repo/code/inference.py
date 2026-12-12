"""Paired block summaries and interval calculations."""
import numpy as np
from scipy import stats

BOOT_DRAWS = 20_000
BOOT_SEED = 981172
STATES = ('completed_delay', 'both_without_delay', 'fit_only', 'held_only', 'neither', 'failure')
LINEAR = {'F': (1, 0), 'G': (0, 1), 'D': (-1, 1), 'F_plus_G': (1, 1), 'F_minus_G': (1, -1)}


def cp(k, n, alpha=.05):
    if not n:
        return (None, None)
    return (float(stats.beta.ppf(alpha/2, k, n-k+1)) if k else 0.,
            float(stats.beta.ppf(1-alpha/2, k+1, n-k)) if k < n else 1.)


def boot_mean(a):
    a = np.asarray(a, dtype=float)
    n = a.shape[0]
    if n == 0:
        return None, None
    idx = np.random.default_rng(BOOT_SEED).integers(n, size=(BOOT_DRAWS, n))
    return a.mean(axis=0), np.quantile(a[idx].mean(axis=1), [.025, .975], axis=0)


def paired_t(a):
    n = len(a)
    if n < 2:
        return None, None
    sels = stats.t.ppf(.975, n-1)*np.std(a, ddof=1)/np.sqrt(n)
    return float(np.mean(a)-sels), float(np.mean(a)+sels)


def mean_box(boxes):
    return tuple(float(np.mean(v)) for v in zip(*boxes)) if boxes else (None, None)


def linear_box(left, right, a, b):
    lo, hi = 0, 0
    for coef, f in zip((a,b), ('F','G')):
        if not coef:
            continue
        x = coef*(right[f+'_lo']-left[f+'_hi'])
        y = coef*(right[f+'_hi']-left[f+'_lo'])
        lo, hi = lo+min(x,y), hi+max(x,y)
    return lo, hi


def risk_box(x, y, field):
    l, r = x[field], y[field]
    return (0 if r is None else r)-(1 if l is None else l), (1 if r is None else r)-(0 if l is None else l)


def arm_summary(cases):
    n = len(cases)
    if not n:
        return {'n': 0}
    fit_only = cases[0]['event_G'] is None
    counts = {s: sum(c['state'] == s for c in cases) for s in (('fit', 'not_fit', 'failure') if fit_only else STATES)}
    assert sum(counts.values()) == n
    full = [c for c in cases if c['full_followup']]
    rise = [c['rise_50_to_G'] for c in full if c['rise_50_to_G'] is not None]
    success = counts.get('completed_delay', 0)
    return {'n': n, 'full_followup_n': len(full), 'event_F_n': sum(c['event_F'] for c in cases),
            'event_G_n': None if fit_only else sum(c['event_G'] for c in cases), 'states': counts,
            'parameters': cases[0]['parameters'], 'rise_n': len(rise),
            'rise_50_G_median': float(np.median(rise)) if rise else None,
            'fit_reversal_run_n': sum((c['fit_reversal_checkpoints'] or 0) > 0 for c in cases),
            'held_reversal_run_n': None if fit_only else sum((c['held_reversal_checkpoints'] or 0) > 0 for c in cases),
            'completed_evaluable_risk_CI_exact': None if fit_only else cp(success, len(full))}


def paired(cases, allocated, key, left_key, right_key, wave, rule, endpoints, margin):
    """Pair matched block cases; left comparator, right intervention."""
    fit_only = endpoints == ('F',)
    meta = {'wave': wave, 'rule': rule, 'comparison': key, 'left_arm': left_key, 'right_arm': right_key}
    rows, eligible, complete = [], [], []
    for block in allocated:
        x, y = cases.get((block, left_key)), cases.get((block, right_key))
        status = x is not None and y is not None
        row = meta | {'block': block, 'both_arms_present': int(status)}
        if status:
            eligible.append((x,y))
            full = x['full_followup'] and y['full_followup']
            jfit = bool(x['event_F'] and y['event_F'])
            jheld = None if fit_only else bool(x['event_G'] and y['event_G'])
            row.update({'horizon': x['horizon'], 'full_followup_both': int(full),
                        'both_event_F': jfit, 'both_event_G': jheld,
                        'all_events': None if fit_only else jfit and jheld,
                        'joint_G_capped': None if fit_only else int(full and not x['event_G'] and not y['event_G'])})
            assert x['horizon'] == y['horizon'] and x['split_sha256'] == y['split_sha256']
            for e in endpoints:
                if e in LINEAR:
                    lo, hi = linear_box(x, y, *LINEAR[e])
                else:
                    lo, hi = risk_box(x, y, e)
                row.update({f'{e}_lower_bound': lo, f'{e}_upper_bound': hi, f'delta_{e}': lo if full else None})
                assert not full or lo == hi
            if full:
                complete.append((x,y,row))
        rows.append(row)
    n, ne = len(complete), len(eligible)
    joint_F = sum(x['event_F'] and y['event_F'] for x,y in eligible)
    joint_G = None if fit_only else sum(x['event_G'] and y['event_G'] for x,y in eligible)
    joint_all = None if fit_only else sum(x['event_G'] and y['event_G'] and x['event_F'] and y['event_F'] for x,y in eligible)
    caps = None if fit_only else sum(z['joint_G_capped'] for _,_,z in complete)
    horizons = {r['horizon'] for r in rows if r['both_arms_present']}
    assert len(horizons) <= 1
    shared = meta | {'allocated_n': len(allocated), 'pair_present_n': ne, 'pair_full_n': n,
                     'joint_F_n': joint_F, 'joint_G_n': joint_G, 'joint_both_clocks_n': joint_all,
                     'joint_G_capped_n': caps, 'horizon': next(iter(horizons), None)}
    a = np.array([[r['delta_'+e] for e in endpoints] for _,_,r in complete], dtype=float)
    estimates, intervals = boot_mean(a)
    out = []
    for j, e in enumerate(endpoints):
        obs = [r for r in rows if r['both_arms_present']]
        contrast = shared | {'endpoint': e, 'unit': 'updates' if e in LINEAR else 'fraction',
                             'estimate': float(estimates[j]) if n else None,
                             'ci_low': float(intervals[0,j]) if n else None, 'ci_high': float(intervals[1,j]) if n else None,
                             'margin': margin if e == 'G' else None}
        contrast['mean_bound_low'], contrast['mean_bound_high'] = mean_box(
            [(r[e+'_lower_bound'], r[e+'_upper_bound']) for r in obs])
        if e in LINEAR and n:
            contrast['ci_t_low'], contrast['ci_t_high'] = paired_t(a[:,j])
        elif e not in LINEAR:
            positive = sum(x[e] == 0 and y[e] == 1 for x,y,_ in complete)
            negative = sum(x[e] == 1 and y[e] == 0 for x,y,_ in complete)
            pos_lo, pos_hi = cp(positive, n, .025)
            neg_lo, neg_hi = cp(negative, n, .025)
            contrast.update({'wide_only_n': positive, 'narrow_only_n': negative,
                             'degenerate_bootstrap': bool(n and contrast['ci_high'] == contrast['ci_low']),
                             'ci_exact_low': max(-1., pos_lo-neg_hi) if n else None,
                             'ci_exact_high': min(1., pos_hi-neg_lo) if n else None})
            assert not n or abs(contrast['estimate']-(positive-negative)/n) < 1e-12
        out.append(contrast)
    if all(e in endpoints for e in ('F','G','D')) and n:
        assert np.all(a[:, endpoints.index('G')]-a[:, endpoints.index('F')] == a[:, endpoints.index('D')])
    return rows, out
