"""Fixed-snapshot sensitivity designs with preserved entrant/task mappings."""
from collections import Counter
from itertools import combinations

import numpy as np

from . import frontier
from .run import MAIN_CAPS, additive, cohort, dump, grid, jsonl_gz, reversal_summary, summarize
from .solvers import Board, RULES, SCALE, lattice
from .sources import OPEN_BASES, OPEN_ELIGIBLE

FRACTIONS_PC = (5, 10, 20, 35, 50, 75)
UNIT_CAPS = (2, 5, 10)
ROSTER_SEEDS = tuple(range(91701, 91711))
RETENTION_PC = (25, 50, 75)


def round_div(n, d):
    q, r = np.divmod(n, d)
    return q + ((r*2 > d) | ((r*2 == d) & (q % 2 == 1)))


def changed(a, b, m):
    out = {}
    for i, r in enumerate(RULES):
        low, high = a[:, i], b[:, i]
        finite = (low <= m) & (high <= m) & (low >= 0) & (high >= 0)
        diff = high[finite] - low[finite]
        out[r] = {'lower_budget': int(((high < low) & finite).sum()),
                  'higher_budget': int(((high > low) & finite).sum()),
                  'unchanged_finite': int(((high == low) & finite).sum()),
                  'both_finite_difference_hist': dict(sorted(Counter(map(int, diff)).items())),
                  'newly_feasible': int(((low == m+1) & (high >= 0) & (high <= m)).sum()),
                  'newly_impossible': int(((high == m+1) & (low >= 0) & (low <= m)).sum()),
                  'both_impossible': int(((low == m+1) & (high == m+1)).sum()),
                  'unresolved': int(((low < 0) | (high < 0)).sum())}
        assert sum(v for k, v in out[r].items() if k != 'both_finite_difference_hist') == len(a)
    return out


def sensitivity(src, out):
    x = lattice(src.shown)
    base = Board(x)
    matched = cohort(base)
    keep_always = np.unique(np.r_[matched, *(np.flatnonzero(base.ranks[r] == 1) for r in RULES)])
    background = np.setdiff1d(np.arange(base.n), keep_always)
    family = {}
    raw_runs = {}
    base_indices = np.arange(base.n)
    task_indices = np.arange(base.m)
    base_meta = {'board': src.name}

    def go(name, b, write, targets, caps, profile, *, roster=None, tasks=None, cofirst=False,
           rules=RULES, extra=None, compare=None, scale=SCALE):
        meta = {'scenario': name, **base_meta}
        d = grid(write, b, targets, caps, profile, meta, cofirst=cofirst,
                 names=rules, diagnostic_targets=targets)
        family[name] = {'target_indices': targets.tolist(), 'roster_indices': (base_indices if roster is None else roster).tolist(),
                        'task_indices': (task_indices if tasks is None else tasks).tolist(),
                        'lattice': scale, 'cofirst': cofirst,
                        'source_indices_of_leaders': {r: (base_indices if roster is None else roster)[b.ranks[r] == 1].tolist() for r in rules},
                        'settings': extra or {}, 'group': {}, 'method_counts': {}, 'vs_reference': {}}
        for cap, (ks, counts) in d.items():
            family[name]['group'][cap] = summarize(ks, b.m, rules)
            family[name]['method_counts'][cap] = counts
            if compare is not None and cap in compare and b.m == base.m and rules == RULES:
                family[name]['vs_reference'][cap] = changed(compare[cap], ks, b.m)
        raw_runs[name] = {cap: ks for cap, (ks, _) in d.items()}
        return raw_runs[name]

    with jsonl_gz(out / f'{src.name}-sensitivity-cases.jsonl.gz') as write:
        ref = go('reference_matched', base, write, matched, (0, *MAIN_CAPS, 100), lambda c: additive(x, c),
                 extra={'caps': 'display points'})
        go('co_first', base, write, matched, (0, *MAIN_CAPS, 100), lambda c: additive(x, c), compare=ref,
           cofirst=True, extra={'caps': 'display points'})
        go('headroom_fraction', base, write, matched, FRACTIONS_PC, lambda p: x + round_div((SCALE-x)*p, 100),
           extra={'caps': 'percent of remaining headroom'})
        for scale in (10**10, 10**13):
            xx = lattice(src.shown, scale)
            b = Board(xx)
            name = f'lattice_{scale}'
            go(name, b, write, matched, (0, *MAIN_CAPS, 100), lambda c: additive(xx, c, scale), compare=ref,
               scale=scale, extra={'caps': 'display points'})
            records = [frontier.record(b, int(p), scale) for p in matched]
            family[name]['inverse_summary'] = reversal_summary(records)
            family[name]['inverse_case_directions'] = {
                str(p): {domain: sorted(row[domain]) for domain in ('main', 'full')}
                for p, row in zip(matched, records, strict=True)}
            family[name]['reranked_cohort_original_indices'] = cohort(b).tolist()
            family[name]['baseline_rank_changed'] = {r: int(np.count_nonzero(b.ranks[r] != base.ranks[r])) for r in RULES}
        if src.counts is not None:
            n = src.counts
            counts = np.rint(src.shown*n).astype(np.int64)
            assert np.array_equal(round_div(counts*SCALE, n), x)
            go('whole_em_answers', base, write, matched, UNIT_CAPS,
               lambda c: round_div(np.minimum(n, counts+(n*c)//100)*SCALE, n), compare=ref,
               extra={'caps': 'display points, whole answer gains only'})
        if src.raw is not None:
            raw = lattice(src.raw)
            go('all_raw', Board(raw), write, matched, (0, *MAIN_CAPS, 100), lambda c: additive(raw, c),
               compare=ref, extra={'caps': 'raw points', 'baseline': 'all six Raw columns'})
            eligible = list(OPEN_ELIGIBLE)

            def response(cap, raw_space):
                u = x.copy()
                if raw_space:
                    mapped = np.clip((np.minimum(1, src.raw[:, eligible]+cap/100) - OPEN_BASES) / (1-OPEN_BASES), 0, 1)
                    u[:, eligible] = np.maximum(x[:, eligible], lattice(mapped))
                else:
                    u[:, eligible] = additive(x[:, eligible], cap)
                return u

            ra = go('four_task_display_response', base, write, matched, UNIT_CAPS, lambda c: response(c, False),
                    extra={'eligible_task_indices': eligible, 'caps': 'display points on eligible tasks'})
            go('four_task_raw_response', base, write, matched, UNIT_CAPS, lambda c: response(c, True), compare=ra,
               extra={'eligible_task_indices': eligible, 'caps': 'raw points on eligible tasks, mapped to display'})
            go('upper_median', base, write, matched, MAIN_CAPS, lambda c: additive(x, c),
               rules=('mean', 'median', 'upper_median', 'borda'), extra={'caps': 'display points'})
            # Reference policy is source publication roster; no metadata filter in main.
            # Preserve identical entrants when filtering the flagged row.
            unflagged = np.array([i for i, meta in enumerate(src.entries) if not meta['Flagged']])
            targets = np.flatnonzero(np.isin(unflagged, matched))
            go('exclude_flagged', Board(x[unflagged]), write, targets, MAIN_CAPS,
               lambda c: additive(x[unflagged], c), roster=unflagged,
               compare={cap: ks[np.isin(matched, unflagged)] for cap, ks in ref.items()},
               extra={'caps': 'display points', 'removed': int(base.n-len(unflagged))})
            # Collapse fullname variants without selecting on any scores. Latest ISO
            # submission date wins; ties broken by lexicographically first eval_name.
            canonical = {}
            for i in sorted(unflagged, key=lambda i: src.entries[i]['id']):
                row = src.entries[i]
                who, date = row['fullname'], row['Submission Date'] or ''
                if who not in canonical or date > (src.entries[canonical[who]]['Submission Date'] or ''):
                    canonical[who] = int(i)
            inds = np.array(sorted(canonical.values()), dtype=np.int64)
            b = Board(x[inds])
            original_match_reps = sorted({canonical[src.entries[p]['fullname']] for p in matched})
            ids = np.flatnonzero(np.isin(inds, original_match_reps))
            go('fullname_fixed_names', b, write, ids, MAIN_CAPS, lambda c: additive(b.x, c), roster=inds,
               extra={'caps': 'display points', 'canonical_policy': 'unflagged, latest submission, smallest eval_name tie break',
                      'original_targets_remapped': {str(p): canonical[src.entries[p]['fullname']] for p in matched}})
            go('fullname_recomputed_cohort', b, write, cohort(b), MAIN_CAPS, lambda c: additive(b.x, c), roster=inds,
               extra={'caps': 'display points', 'selection': 'recompute top-20 union minus any leaders'})

        for task in range(base.m):
            ts = task_indices[task_indices != task]
            xx = x[:, ts]
            go(f'omit_task_{task}', Board(xx), write, matched, MAIN_CAPS, lambda c: additive(xx, c), tasks=ts,
               extra={'caps': 'display points', 'omitted_task': src.tasks[task]})

        for retained in RETENTION_PC:
            for seed in ROSTER_SEEDS:
                rng = np.random.default_rng(seed)
                perm = rng.permutation(background)
                size = (len(background)*retained + 50)//100
                idx = np.sort(np.r_[keep_always, perm[:size]])
                b = Board(x[idx])
                t = np.flatnonzero(np.isin(idx, matched))
                ans = go(f'roster_{retained}_{seed}', b, write, t, MAIN_CAPS, lambda c: additive(b.x, c),
                         roster=idx, compare=ref, extra={'caps': 'display points', 'seed': seed, 'background_retention_pc': retained})
                assert np.array_equal(idx[t], matched)
                for cap, ks in ans.items():
                    assert np.array_equal(ks[:, :2], ref[cap][:, :2])

    compact = perturbation_summary(base, raw_runs, ref)
    dump(out / f'{src.name}-sensitivity-summary.json', {'board': src.name, 'designs': family})
    dump(out / f'{src.name}-perturbation-summary.json', {'board': src.name, **compact})
    print(src.name, 'sensitivity scenarios:', len(family), flush=True)


def signs(ka, kb, m):
    known = (ka >= 0) & (kb >= 0)
    out = np.sign(kb-ka)
    out[~known] = 2
    return out


def perturbation_summary(base, raw_runs, ref):
    def stat(vals):
        return {'minimum': float(np.min(vals)), 'median': float(np.median(vals)), 'maximum': float(np.max(vals))}

    counts = {'omit_task': {}, 'roster': {}}
    for cap in MAIN_CAPS:
        groups = [('omit_task', None, [v[cap] for k, v in raw_runs.items() if k.startswith('omit_task_')])]
        groups.extend(('roster', r, [v[cap] for k, v in raw_runs.items() if k.startswith(f'roster_{r}_')])
                      for r in RETENTION_PC)
        for label, retention, results in groups:
            m = base.m - int(label == 'omit_task')
            cube = np.array(results)
            win = (cube >= 0) & (cube <= m)
            refwin = (ref[cap] >= 0) & (ref[cap] <= base.m)
            a = {'n_perturbations': len(cube), 'n_targets': cube.shape[1],
                 'rules': {}, 'pairs': {}, 'unresolved': int((cube < 0).sum())}
            for ri, rule in enumerate(RULES):
                dif = cube[:, :, ri]/m - ref[cap][None, :, ri]/base.m
                vals = dif[win[:, :, ri] & refwin[None, :, ri]]
                a['rules'][rule] = {'reach_count': stat(win[:, :, ri].sum(axis=1)),
                                    'targets_with_feasibility_change': int(np.any(win[:, :, ri] != refwin[None, :, ri], axis=0).sum()),
                                    'joint_finite_fractional_budget_difference': stat(vals) if len(vals) else None,
                                    'joint_finite_n_case_pairs': len(vals)}
            for i, j in combinations(range(len(RULES)), 2):
                ps = signs(cube[..., i], cube[..., j], m)
                bs = signs(ref[cap][:, i], ref[cap][:, j], base.m)
                t = {'a_fewer': stat((ps == 1).sum(axis=1)), 'b_fewer': stat((ps == -1).sum(axis=1)),
                     'same': stat((ps == 0).sum(axis=1)), 'targets_with_sign_change': int(np.any((ps != 2) & (bs != 2) & (ps != bs), axis=0).sum()),
                     'targets_with_strict_order_flip': int(np.any((ps != 2) & (bs != 2) & (ps*bs == -1), axis=0).sum())}
                a['pairs'][f'{RULES[i]}__{RULES[j]}'] = t
            if retention:
                counts[label].setdefault(cap, {})[retention] = a
            else:
                counts[label][cap] = a
    return counts
