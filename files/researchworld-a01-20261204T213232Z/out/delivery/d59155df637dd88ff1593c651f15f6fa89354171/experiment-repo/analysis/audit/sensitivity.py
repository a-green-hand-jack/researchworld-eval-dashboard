"""Paired sensitivity checks: response, scale, ties, roster, and task composition."""
from collections import Counter
from contextlib import ExitStack
from dataclasses import replace
import itertools

import numpy as np

from .data import OPEN_CHANCE, quantize
from .exact import Board, RULES, _win, Certificate, solve_median, twice_median
from .run import ANCHORS, CASE_FIELDS, GRID, PAIR_STATES, dump, lattice_cap, pair_state, run_inverse, table, write_case

ROSTER_SEEDS = tuple(range(1301, 1311))
RETENTION = (25, 50, 75)
HEADROOM_FRACTIONS = (5, 10, 20, 35, 50, 75)
ALT_Q = (10**9, 10**14)


def additive(d, board, cap, q):
    return np.minimum(q, board.x + lattice_cap(cap, q))


def headroom(d, board, cap, q):
    # Integer round to nearest, half to even, applied to the gain. On q=10^12
    # the rule is conceptually the fractional gain applied to the lattice score.
    a, r = np.divmod(cap*(q-board.x), 100)
    return board.x + a + ((r > 50) | ((r == 50) & (a % 2 == 1)))


def em_answers(d, board, cap, q):
    n = d.denominators
    c = np.rint(d.source*n).astype(np.int64)
    return quantize(np.minimum(n, c+(n*cap)//100)/n, q)


def partial_display(d, board, cap, q):
    use = np.isfinite(OPEN_CHANCE)
    u = board.x.copy()
    u[:, use] = additive(d, board, cap, q)[:, use]
    return u


def partial_raw(d, board, cap, q):
    use = np.isfinite(OPEN_CHANCE)
    chance = OPEN_CHANCE[use]
    mapped = np.clip((np.minimum(1, d.raw[:, use]+cap/100)-chance)/(1-chance), 0, 1)
    u = board.x.copy()
    u[:, use] = np.maximum(u[:, use], quantize(mapped, q))
    return u


def upper_median(b, u, i):
    x = b.x[i]
    h = b.m//2
    orig = np.sort(b.x, axis=1)[:, h]
    orig[i] = -1
    threshold = int(orig.max())
    s = b.m-h-np.count_nonzero(x > threshold)
    eligible = np.flatnonzero((x <= threshold) & (u > threshold))
    if s <= 0:
        c = _win([], 'baseline')
    elif len(eligible) < s:
        c = Certificate(None, 'all_tasks_fail', lower=b.m+1)
    else:
        c = _win(eligible[:s], 'upper_central_threshold')
    y = x.copy()
    if c.support is None:
        y[:] = u
    else:
        y[c.support] = u[c.support]
    c.replay_margin = int(np.sort(y)[h] - threshold)
    assert (c.replay_margin > 0) == (c.k is not None)
    return c, int(np.argmax(orig))


def direction(a, ref):
    state = pair_state(a, ref)
    return {'a_only': 'becomes_reachable', 'b_only': 'becomes_unreachable', 'a_fewer': 'fewer_tasks',
            'b_fewer': 'more_tasks'}.get(state, state)


def run_sensitivity(p, d, q):
    p.mkdir(parents=True, exist_ok=True)
    base = Board(quantize(d.source, q))
    fixed = d.ids[base.matched]
    overlaps = {}
    controlled_metadata = {}
    baseline = {}
    for cap in GRID:
        u = additive(d, base, cap, q)
        baseline[cap] = {i: {r: base.solve(r, i, u[i]) for r in RULES} for i in base.matched}
    base_i = {id_: i for i, id_ in enumerate(d.ids)}

    with ExitStack() as stack:
        case = stack.enter_context(table(p / 'sensitivity_cases.csv.gz', 'scenario variant population cap_unit precision co_first roster_size ' + CASE_FIELDS))
        paired = stack.enter_context(table(p / 'sensitivity_paired.csv.gz', 'board scenario variant population cap_unit cap n tasks roster_size rule_a rule_b ' + ' '.join(PAIR_STATES)))
        compare = stack.enter_context(table(p / 'sensitivity_deltas.csv.gz', 'board scenario variant population reference cap_unit cap n tasks roster_size rule becomes_reachable becomes_unreachable fewer_tasks more_tasks finite_tie both_unreachable unresolved'))
        reach = stack.enter_context(table(p / 'sensitivity_reach.csv.gz', 'board scenario variant population cap_unit cap n tasks roster_size rule budget reachable unresolved'))
        roster = stack.enter_context(table(p / 'roster_members.csv.gz', 'board retention_percent seed entrant'))
        control = stack.enter_context(table(p / 'upper_median_cases.csv.gz', 'board cap entrant status k support replay_margin rival median_status median_k relation'))
        champion = stack.enter_context(table(p / 'fixed_champion_cases.csv.gz',
                    'board cap entrant mean_champion median_rival strict_mean_k all_rival_median_k head_to_head_median_k head_to_head_status support replay_margin relation'))
        # Common-rival identity diagnostic. Mean already faces this opponent
        # in every primary case. This median clearance is NOT first place.
        mean_champion = int(base.base_order['mean'][0])
        for cap in GRID:
            u = additive(d, base, cap, q)
            for i in base.matched:
                x = base.x[i]
                t = base.base['median'][mean_champion]
                c = solve_median(x, u[i], t)
                y = u[i].copy() if c.k is None else x.copy()
                if c.support is not None:
                    y[c.support] = u[i, c.support]
                margin = int(twice_median(y)-t)
                assert (margin > 0) == (c.status == 'optimal')
                ref = baseline[cap][i]['median']
                assert ref.k is None or (c.k is not None and c.k <= ref.k)
                champion(d.board, cap, d.ids[i], d.ids[mean_champion], d.ids[base.rival('median', i)],
                         baseline[cap][i]['mean'].k, ref.k, c.k, c.status,
                         '|'.join(d.tasks[c.support]) if c.support is not None else '', margin, direction(c, ref))

        def evaluate(s, variant, dic, caps, endpoints=additive, unit='points', co=False,
                     precision=q, scope='matched', compare_to='primary', prior=None):
            b = Board(quantize(dic.source, precision))
            indices = (np.arange(b.n) if scope == 'all' else b.matched if scope == 'reselected'
                       else np.flatnonzero(np.isin(dic.ids, fixed)))
            assert len(indices) > 0
            out = {}
            for cap in caps:
                u = endpoints(dic, b, cap, precision)
                assert np.all((u >= b.x) & (u <= precision))
                scores, diffs = {}, {r: Counter() for r in RULES}
                for i in indices:
                    key = dic.ids[i]
                    row = {r: b.solve(r, i, u[i], co) for r in RULES}
                    scores[key] = row
                    for r, cert in row.items():
                        def rowput(*fields):
                            case(s, variant, scope, unit, precision, int(co), b.n, *fields)
                        write_case(rowput, dic, b, cap, i, r, cert)
                        if prior is not None and key in prior[cap]:
                            diffs[r][direction(cert, prior[cap][key][r])] += 1
                        elif compare_to == 'primary' and base_i[key] in baseline[cap]:
                            diffs[r][direction(cert, baseline[cap][base_i[key]][r])] += 1
                out[cap] = scores
                record = (dic.board, s, variant, scope, unit, cap, len(indices), b.m, b.n)
                for a, c in itertools.combinations(RULES, 2):
                    t = Counter(pair_state(row[a], row[c]) for row in scores.values())
                    paired(*record, a, c, *(t[k] for k in PAIR_STATES))
                for r in RULES:
                    k = np.array([row[r].k if row[r].status == 'optimal' else b.m+1 for row in scores.values()])
                    bad = sum(row[r].status == 'unresolved' for row in scores.values())
                    for budget in range(b.m+1):
                        reach(*record, r, budget, int(np.sum(k <= budget)), bad)
                    counts = diffs[r]
                    if counts:
                        compare(dic.board, s, variant, scope, compare_to, unit, cap, sum(counts.values()), b.m, b.n, r,
                                *[counts[k] for k in ('becomes_reachable','becomes_unreachable','fewer_tasks','more_tasks','finite_tie','both_unreachable','unresolved')])
                    if s == 'roster' and r != 'borda':
                        assert counts['finite_tie'] + counts['both_unreachable'] == len(indices)
                    if s == 'whole_answer':
                        assert counts['becomes_reachable'] == counts['fewer_tasks'] == 0
                    if s == 'co_first':
                        assert counts['becomes_unreachable'] == counts['more_tasks'] == 0
            return out, b

        evaluate('headroom', 'fraction', d, HEADROOM_FRACTIONS, headroom, 'percent_headroom', compare_to='none')
        evaluate('co_first', 'co_first', d, GRID, co=True)
        for precision in ALT_Q:
            _, b = evaluate('precision', str(precision), d, GRID, precision=precision)
            # Hold the primary target selection fixed even if alternative precision
            # changed baseline ranks at the cutoff or the rank-one sets.
            b.matched = np.flatnonzero(np.isin(d.ids, fixed))
            folder = p / f'precision-{precision}'
            folder.mkdir(exist_ok=True)
            run_inverse(folder, d, b, precision)
        if d.board == 'helm':
            evaluate('whole_answer', 'pinned_test_denominators', d, ANCHORS, em_answers)
        else:
            evaluate('scale', 'all_raw', replace(d, source=d.raw), GRID, unit='raw_points')
            use = np.flatnonzero(np.isfinite(OPEN_CHANCE))
            indices = base.matched
            controlled_metadata = {'baseline_below_chance': {}, 'matched_endpoint_comparisons': {},
                                   'matched_rows': int(len(indices)), 'total_rows': int(base.n)}
            for j in use:
                r0, chance = d.raw[:, j], float(OPEN_CHANCE[j])
                controlled_metadata['baseline_below_chance'][str(d.tasks[j])] = {
                    'chance': chance, 'all_below': int(np.count_nonzero(r0 < chance)),
                    'matched_below': int(np.count_nonzero(r0[indices] < chance)),
                    'matched_equal': int(np.count_nonzero(r0[indices] == chance)),
                    'matched_min_raw': float(r0[indices].min())}
            for cap in ANCHORS:
                v = partial_raw(d, base, cap, q)[indices] - partial_display(d, base, cap, q)[indices]
                controlled_metadata['matched_endpoint_comparisons'][str(cap)] = {
                    str(t): {'raw_lower': int(np.sum(v[:, j]<0)), 'raw_equal': int(np.sum(v[:, j]==0)),
                             'raw_higher': int(np.sum(v[:, j]>0))} for j, t in enumerate(d.tasks)}
            prev, _ = evaluate('controlled_units', 'four_display_endpoints', d, ANCHORS, partial_display)
            evaluate('controlled_units', 'four_raw_mapped_endpoints', d, ANCHORS, partial_raw,
                     unit='raw_points', compare_to='four_display_endpoints', prior=prev)
            for cap in GRID:
                u = additive(d, base, cap, q)
                for i in base.matched:
                    c, r = upper_median(base, u[i], i)
                    ref = baseline[cap][i]['median']
                    control(d.board, cap, d.ids[i], c.status, c.k, '|'.join(d.tasks[c.support]) if c.support is not None else '',
                            c.replay_margin, d.ids[r], ref.status, ref.k, direction(c, ref))

        # Identity/filter: maximum official mean representative per model label,
        # eval ID as deterministic secondary key; declared filter flags only.
        sorted_i = np.lexsort((d.ids, -d.published))
        seen = set()
        representatives = []
        for j in sorted_i:
            if d.models[j] not in seen:
                representatives.append(j)
                seen.add(d.models[j])
        # Select one representative for each identical *quantized displayed*
        # score vector, using the lexicographically first evaluation ID.
        alpha = np.argsort(d.ids, kind='stable')
        _, unique_vector = np.unique(base.x[alpha], axis=0, return_index=True)
        for v, ids in [('one_per_model_label', np.sort(representatives)), ('unflagged', np.flatnonzero(~d.flagged)),
                       ('one_per_score_vector', np.sort(alpha[unique_vector]))]:
            if len(ids) == base.n:
                overlaps[v] = {'identical_roster': True, 'roster': int(len(ids)), 'matched': int(len(fixed)), 'removed_primary_targets': []}
            else:
                dic = d.select(np.array(ids))
                evaluate('identity_filter', v, dic, ANCHORS)
                _, b = evaluate('identity_filter', v, dic, ANCHORS, scope='reselected')
                dest = p / f'identity-{v}'
                dest.mkdir(exist_ok=True)
                run_inverse(dest, dic, b, q)
                kept_primary = np.flatnonzero(np.isin(dic.ids, fixed))
                overlaps[v] = {'identical_roster': False, 'roster': int(len(ids)), 'reselected': int(len(b.matched)),
                               'removed_primary_targets': sorted(set(fixed)-set(dic.ids)),
                               'newly_selected': sorted(set(dic.ids[b.matched])-set(fixed)),
                               'primary_not_reselected': sorted(set(fixed)-set(dic.ids[b.matched]))}
                b.matched = kept_primary
                dest = p / f'identity-{v}-primary-intersection'
                dest.mkdir(exist_ok=True)
                run_inverse(dest, dic, b, q)

        if base.m > 1:
            for j, task in enumerate(d.tasks):
                dic = d.select(cols=np.arange(base.m)!=j)
                evaluate('leave_one_task_out', task, dic, ANCHORS)
        must = np.union1d(base.leaders, base.matched)
        bg = np.setdiff1d(np.arange(base.n), must)
        for pct in RETENTION:
            for seed in ROSTER_SEEDS:
                rng = np.random.default_rng(seed)
                # Within each seed, smaller samples are nested in larger ones.
                indices = np.union1d(must, rng.permutation(bg)[:len(bg)*pct//100])
                for i in indices:
                    roster(d.board, pct, seed, d.ids[i])
                evaluate('roster', f'{pct}%-{seed}', d.select(indices), ANCHORS)
    dump(p / 'sensitivity_settings.json', {'precision': q, 'alternate_precision': list(ALT_Q),
         'additive_caps': list(GRID), 'anchor_caps': list(ANCHORS), 'headroom_percent': list(HEADROOM_FRACTIONS),
         'roster_background_retention_percent': list(RETENTION), 'roster_seeds': list(ROSTER_SEEDS),
         'identity': overlaps, 'matched_ids_in_primary_order': fixed.tolist(),
         'controlled_four_task_units': controlled_metadata or None})
    print(f'{d.board}: sensitivity suite finished', flush=True)
