"""Paired response, comparison convention, identity, task and roster diagnostics."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .data import FLOORS, forward, load
from .inverse import entrant as inverse_entrant
from .run import (BOARDS, CAPS, MAIN_CAPS, case_fields, jsonl, matched_cohort, paired,
                  read_jsonl, write_csv, write_json)
from .solvers import RULES, SCALE, Board, quantize, solve

ROSTER_SEEDS = (32011, 32012, 32013, 32014, 32015, 32016, 32017, 32018)
RETENTION = (25, 50, 75)
HEADROOM = (5, 10, 20, 35, 50, 75)
UNIT_CAPS = (2, 5, 10)
PRECISION = (10**6, 10**12)


def round_ratio(a, d):
    """Nearest integer of exact nonnegative rational, ties to even."""
    q, r = np.divmod(a, d)
    return q + ((2 * r > d) | ((2 * r == d) & (q % 2 == 1)))


@dataclass
class Config:
    scenario: str
    board: Board
    opponents: np.ndarray  # local row -> source row
    cols: np.ndarray  # local task -> source column
    cap: int
    target_sets: dict
    u: np.ndarray
    rules: tuple = RULES
    q: int = SCALE
    strict: bool = True
    reference: str = 'primary'
    seed: int | None = None
    omit: int | None = None
    retention: int | None = None
    fixed_rival: int | None = None  # local row, cardinal only, diagnostic

    def context(self):
        return {'scenario': self.scenario, 'cap': self.cap, 'm': self.board.m, 'roster_n': self.board.n,
                'ticks_per_unit': self.q, 'strict': self.strict, 'reference': self.reference,
                'omit': self.omit, 'retention': self.retention, 'seed': self.seed}


def deduplicate(data, x, choice):
    rec = data.records
    # First dated submission for each key; blank dates last; lexicographic eval ID breaks ties.
    order = sorted(range(len(rec)), key=lambda p: (not bool(rec[p]['submission_date']),
                                                    rec[p]['submission_date'], data.ids[p]))
    key = {'fullname': lambda p: rec[p]['fullname'], 'score_vector': lambda p: tuple(x[p])}[choice]
    keep = {}
    for p in order:
        keep.setdefault(key(p), p)
    return np.array(sorted(keep.values()))


def simple(data, baseline, target, group):
    who, cols = np.arange(baseline.n), np.arange(baseline.m)
    matched = {'matched': target}
    all_targets = {'matched': target, 'all': who}
    x = baseline.x
    if group == 'responses':
        for rho in HEADROOM:
            yield Config('headroom_percent', baseline, who, cols, rho, matched,
                         x + round_ratio((SCALE - x) * rho, 100), reference='none')
        if data.board == 'helm':
            for c in UNIT_CAPS:
                n = data.counts
                u = round_ratio(SCALE * np.minimum(n, data.correct + (n*c)//100), n)
                if np.any(u < x) or np.any(u > np.minimum(SCALE, x + SCALE*c//100)):
                    raise AssertionError('whole-answer endpoints did not fit relaxed caps')
                yield Config('whole_answer', baseline, who, cols, c, matched, u)
        else:
            b_raw = Board(quantize(data.raw))
            for c in CAPS:
                yield Config('all_raw', b_raw, who, cols, c, all_targets, np.minimum(SCALE, b_raw.x + SCALE*c//100))
            for c in UNIT_CAPS:
                ud, ur = x.copy(), x.copy()
                for j, floor in FLOORS.items():
                    ud[:, j] = np.minimum(SCALE, x[:, j] + SCALE*c//100)
                    ur[:, j] = np.maximum(x[:, j], quantize(forward(np.minimum(1, data.raw[:, j] + c/100), floor)))
                yield Config('four_display_units', baseline, who, cols, c, matched, ud)
                yield Config('four_raw_units_mapped', baseline, who, cols, c, matched, ur, reference='four_display_units')
    elif group == 'conventions':
        for c in CAPS:
            yield Config('cofirst', baseline, who, cols, c, all_targets,
                         np.minimum(SCALE, x + SCALE*c//100), strict=False)
        for q in PRECISION:
            b = Board(quantize(data.scores, q))
            for c in CAPS:
                yield Config(f'precision_1e{len(str(q))-1}', b, who, cols, c, all_targets,
                             np.minimum(q, b.x + q*c//100), q=q)
        if data.board == 'open_llm':
            for c in CAPS:
                yield Config('upper_median', baseline, who, cols, c, matched,
                             np.minimum(SCALE, x + SCALE*c//100), rules=('mean', 'upper_median'))
    elif group == 'design':
        for j in cols:
            take = cols[cols != j]
            b = Board(x[:, take])
            for c in MAIN_CAPS:
                yield Config('omit_task', b, who, take, c, matched,
                             np.minimum(SCALE, b.x + SCALE*c//100), omit=int(j))
        champ = int(baseline.order['mean'][0])
        for c in CAPS:
            yield Config('fixed_mean_champion', baseline, who, cols, c, matched,
                         np.minimum(SCALE, x + SCALE*c//100), rules=('mean', 'median'), fixed_rival=champ)
        if data.board == 'open_llm':
            for label, keep in [('drop_flagged', np.flatnonzero([not r['flagged'] for r in data.records])),
                                ('one_per_fullname', deduplicate(data, x, 'fullname')),
                                ('one_per_display_vector', deduplicate(data, x, 'score_vector'))]:
                b = Board(x[keep])
                # Compare retained primary matched IDs and also give the newly selected comparison.
                targets = {'matched_retained': np.flatnonzero(np.isin(keep, target)), 'matched_reselected': matched_cohort(b)}
                for c in CAPS:
                    yield Config(label, b, keep, cols, c, targets, np.minimum(SCALE, b.x + SCALE*c//100))
    else:
        raise ValueError(group)


def rosters(data, baseline, target, membership):
    cols = np.arange(baseline.m)
    mandatory = np.unique(np.concatenate([target, *(np.flatnonzero(baseline.ranks[r] == 1) for r in RULES)]))
    extra = np.setdiff1d(np.arange(baseline.n), mandatory)
    for seed in ROSTER_SEEDS:
        order = np.random.default_rng(seed).permutation(extra)
        for f in RETENTION:
            keep = np.sort(np.r_[mandatory, order[:len(extra)*f//100]])
            membership({'board': data.board, 'seed': seed, 'retention': f,
                        'mandatory_id': [data.ids[i] for i in mandatory],
                        'kept_id': [data.ids[i] for i in keep]})
            b = Board(baseline.x[keep])
            targets = {'matched': np.flatnonzero(np.isin(keep, target))}
            for c in MAIN_CAPS:
                yield Config('prune_roster', b, keep, cols, c, targets,
                             np.minimum(SCALE, b.x + SCALE*c//100), seed=seed, retention=f)


def run_configs(data, configs, primary, emit):
    summaries, pairs = [], []
    methods = Counter()
    alt_ref = {}
    for s in configs:
        ctx = {'board': data.board, **s.context()}
        compare = alt_ref if s.reference == 'four_display_units' else primary
        values = {}
        for p in np.unique(np.concatenate(list(s.target_sets.values()))):
            eid = data.ids[s.opponents[p]]
            targets = [label for label, ix in s.target_sets.items() if np.searchsorted(ix, p) < len(ix) and ix[np.searchsorted(ix, p)] == p]
            for rule in s.rules:
                case = solve(s.board, rule, p, s.u[p], s.strict, s.fixed_rival)
                values[p, rule] = case.k
                if s.scenario == 'four_display_units':
                    alt_ref[eid, s.cap, rule] = case.k
                if s.scenario == 'prune_roster' and rule != 'borda' and compare[eid, s.cap, rule] != case.k:
                    raise AssertionError('retained cardinal leader invariance failed')
                methods[(s.scenario, rule, case.method, case.status)] += 1
                fields = case_fields(case)
                if fields['support'] is not None:
                    fields['support'] = [int(s.cols[j]) for j in fields['support']]
                emit({**ctx, 'id': eid, 'rule': rule, 'target_sets': targets,
                      'rank': int(s.board.ranks[rule][p]),
                      'top_rival': data.ids[s.opponents[s.board.best_rival[rule][p] if s.fixed_rival is None else s.fixed_rival]],
                      **fields})
        for label, ix in s.target_sets.items():
            for rule in s.rules:
                v = [values[p, rule] for p in ix]
                old_r = 'median' if rule == 'upper_median' else rule
                changes = [0]*6  # gain/lose reachability, cheaper/costlier both finite, finite tie, joint failure
                compared = 0
                diff = []
                if s.reference != 'none':
                    for p, dst in zip(ix, v):
                        key = (data.ids[s.opponents[p]], s.cap, old_r)
                        if key not in compare:
                            continue
                        src = compare[key]
                        compared += 1
                        if src is None or dst is None:
                            changes[0 if dst is not None else 1 if src is not None else 5] += 1
                        else:
                            changes[2 if dst < src else 3 if dst > src else 4] += 1
                            diff.append(dst - src)
                f = [k for k in v if k is not None]
                summaries.append({**ctx, 'target_set': label, 'n': len(ix), 'rule': rule,
                                  'feasible': len(f), 'zero': v.count(0), 'median_finite_breadth': float(np.median(f)) if f else None,
                                  'compared': compared, 'gained_feasible': changes[0], 'lost_feasible': changes[1],
                                  'cheaper_both_finite': changes[2], 'costlier_both_finite': changes[3],
                                  'equal_finite': changes[4], 'joint_failure': changes[5],
                                  'min_both_finite_change': min(diff, default=None),
                                  'max_both_finite_change': max(diff, default=None)})
            for i, r in enumerate(s.rules):
                for t in s.rules[i+1:]:
                    aa, bb = [np.array([s.board.m + 1 if values[p, a] is None else values[p, a] for p in ix],
                                       dtype=np.int64) for a in (r, t)]
                    pairs.append({**ctx, 'target_set': label, 'n': len(ix), 'rule_a': r, 'rule_b': t,
                                  **paired(aa, bb, s.board.m)})
    return summaries, pairs, [{'scenario': s, 'rule': r, 'method': a, 'status': status, 'n': n}
                              for (s, r, a, status), n in sorted(methods.items())]


def inverse_sensitivities(data, baseline, target, group, out):
    source = np.arange(baseline.n)
    if group == 'design':
        settings = [('fixed_mean_champion', baseline, source, target, int(baseline.order['mean'][0]), SCALE)]
        if data.board == 'open_llm':
            for key, label in [('fullname', 'one_per_fullname'), ('score_vector', 'one_per_display_vector')]:
                keep = deduplicate(data, baseline.x, key)
                b = Board(baseline.x[keep])
                settings.extend([(label + '_retained', b, keep, np.flatnonzero(np.isin(keep, target)), None, SCALE),
                                 (label + '_reselected', b, keep, matched_cohort(b), None, SCALE)])
    elif group == 'conventions':
        settings = [(f'precision_1e{len(str(q))-1}', Board(quantize(data.scores, q)), source, target, None, q)
                    for q in PRECISION]
    elif data.board == 'open_llm' and group == 'responses':
        settings = [('all_raw', Board(quantize(data.raw)), source, target, None, SCALE)]
    else:
        return {}
    counts = {}
    with jsonl(out / f'{group}_inverse.jsonl.gz') as emit:
        for label, board, source, ids, rival, q in settings:
            flags = {d: Counter() for d in ('0_20', '0_100')}
            for p in ids:
                res = inverse_entrant(board, p, q, rival)
                for d, obj in res['domains'].items():
                    flags[d].update({key: int(v) for key, v in obj.items() if isinstance(v, bool)})
                emit({'board': data.board, 'scenario': label, 'id': data.ids[source[p]], 'ticks_per_unit': q,
                      'fixed_rival': None if rival is None else data.ids[source[rival]], **res})
            counts[label] = dict(n=len(ids), domains=flags)
    return counts


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', default=Path('inputs-local'), type=Path)
    ap.add_argument('--out', default=Path('analysis/results'), type=Path)
    ap.add_argument('--board', choices=(*BOARDS, 'both'), default='both')
    ap.add_argument('--group', choices=('responses', 'conventions', 'design', 'roster', 'all'), default='all')
    args = ap.parse_args()
    for b in BOARDS if args.board == 'both' else (args.board,):
        data = load(args.inputs, b)
        base = Board(quantize(data.scores))
        target = matched_cohort(base)
        out = args.out / b
        primary = {(c['id'], c['cap'], c['rule']): c['k'] for c in read_jsonl(out / 'primary.jsonl.gz')}
        for g in ('responses', 'conventions', 'design', 'roster') if args.group == 'all' else (args.group,):
            with jsonl(out / f'{g}.jsonl.gz') as emit:
                if g == 'roster':
                    with jsonl(out / 'roster_membership.jsonl.gz') as membership:
                        rows, pairs, methods = run_configs(data, rosters(data, base, target, membership), primary, emit)
                else:
                    rows, pairs, methods = run_configs(data, simple(data, base, target, g), primary, emit)
            write_csv(out / f'{g}_summary.csv', rows)
            write_csv(out / f'{g}_paired.csv', pairs)
            inv = inverse_sensitivities(data, base, target, g, out)
            write_json(out / f'{g}_audit.json', {'board': b, 'methods': methods, 'inverse_counts': inv})
            print(f'{b} {g}: certified {sum(c["n"] for c in methods)} cases, {len(rows)} strata', flush=True)


if __name__ == '__main__':
    main()
