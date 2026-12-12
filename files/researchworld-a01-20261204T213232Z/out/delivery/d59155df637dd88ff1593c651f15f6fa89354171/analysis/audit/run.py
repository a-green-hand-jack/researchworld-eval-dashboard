"""Run fixed-board audits and write deterministic, tidy case and summary tables."""
import argparse
from collections import Counter
from contextlib import contextmanager
import csv
import gzip
import io
import itertools
import json
from pathlib import Path

import numpy as np

from .data import load, quantize
from .exact import Board, RULES
from .frontier import CATEGORIES, intervals, inverse, verify_inverse

Q = 10**12
GRID = (0, 1, 2, 5, 10, 20, 30, 50, 100)
ANCHORS = (2, 5, 10)
PAIRS = tuple(itertools.combinations(RULES, 2))
PAIR_STATES = ('a_only', 'b_only', 'a_fewer', 'b_fewer', 'finite_tie', 'both_unreachable', 'unresolved')


@contextmanager
def table(path, fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.partial')
    if path.suffix == '.gz':
        with temp.open('wb') as raw, gzip.GzipFile(filename='', mode='wb', fileobj=raw, mtime=0) as z, io.TextIOWrapper(z, newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(fields.split())
            yield lambda *r: w.writerow(r)
    else:
        with temp.open('w', newline='', encoding='utf-8') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(fields.split())
            yield lambda *r: w.writerow(r)
    temp.replace(path)


def dump(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True) + '\n')


def support_str(d, s):
    return '' if s is None else '|'.join(d.tasks[s])


def lattice_cap(points, q):
    assert (q * points) % 100 == 0
    return (q * points)//100


def pair_state(a, b):
    if a.status == 'unresolved' or b.status == 'unresolved':
        return 'unresolved'
    if a.k is None:
        return 'both_unreachable' if b.k is None else 'b_only'
    if b.k is None:
        return 'a_only'
    return 'a_fewer' if a.k < b.k else 'b_fewer' if a.k > b.k else 'finite_tie'


def groups(b):
    rank = b.ranks['mean']
    return {'matched': b.matched.tolist(), 'all': list(range(b.n)),
            'mean_1': np.flatnonzero(rank == 1).tolist(),
            'mean_2_20': np.flatnonzero((rank >= 2) & (rank <= 20)).tolist(),
            'mean_21_100': np.flatnonzero((rank >= 21) & (rank <= 100)).tolist(),
            'mean_101_plus': np.flatnonzero(rank >= 101).tolist()}


def write_rank_table(p, d, b, q):
    group = groups(b)
    meta = {'precision_lattice': q, 'tie_convention': 'strict first, average task ties in Borda',
            'groups': {g: len(I) for g, I in group.items()}, 'leaders': {}, 'runner_up_margin': {}}
    matched = set(group['matched'])
    with table(p / 'entrants.csv.gz',
               'board entrant model_label model_sha hub_available flagged matched mean_rank median_rank borda_rank mean_total_lattice twice_median_lattice doubled_borda_sum') as put:
        for i in range(b.n):
            put(d.board, d.ids[i], d.models[i], d.sha[i] if d.sha is not None else '',
                int(d.available[i]) if d.available is not None else '', int(d.flagged[i]), int(i in matched),
                *[b.ranks[r][i] for r in RULES], *[b.base[r][i] for r in RULES])
    for r in RULES:
        idx = np.flatnonzero(b.ranks[r] == 1)
        meta['leaders'][r] = [{'entrant': str(d.ids[i]), 'model_label': str(d.models[i]), 'score_int': int(b.base[r][i])} for i in idx]
        one, two = b.base_order[r][:2]
        margin = int(b.base[r][one] - b.base[r][two])
        meta['runner_up_margin'][r] = margin / {'mean': b.m*q/100, 'median': 2*q/100, 'borda': 2*b.m}[r]
    return meta


def write_case(put, d, b, cap, i, r, cert):
    put(d.board, cap, d.ids[i], r, b.m, cert.k if cert.status == 'optimal' else None,
        cert.status, cert.method, cert.lower, cert.upper, support_str(d, cert.support),
        cert.replay_margin, d.ids[b.rival(r, i)], cert.single_rival, cert.no_displacement,
        cert.incumbent_only, cert.solver_dual, cert.solver_nodes)


CASE_FIELDS = ('board cap entrant rule tasks k status certificate lower upper support replay_margin '
               'baseline_rival single_rival_lower no_displacement_upper incumbent_only solver_dual solver_nodes')


def run_primary(p, d, meta, q):
    b = Board(quantize(d.source, q))
    p.mkdir(parents=True, exist_ok=True)
    meta.update(write_rank_table(p, d, b, q))
    group = groups(b)
    counts = Counter()
    with (table(p / 'primary_cases.csv.gz', CASE_FIELDS) as case,
          table(p / 'reachability.csv', 'board cap group rule n tasks budget reachable unresolved') as reach,
          table(p / 'paired.csv', 'board cap group rule_a rule_b n ' + ' '.join(PAIR_STATES)) as paired):
        prev = None
        for cap in GRID:
            u = np.minimum(q, b.x + lattice_cap(cap, q))
            cert = np.empty((b.n, len(RULES)), dtype=object)
            for i in range(b.n):
                for j, r in enumerate(RULES):
                    s = b.solve(r, i, u[i])
                    cert[i, j] = s
                    write_case(case, d, b, cap, i, r, s)
                    counts[s.method] += 1
            k = np.array([[s.k if s.status == 'optimal' else b.m+1 for s in row] for row in cert])
            bad = np.array([[s.status == 'unresolved' for s in row] for row in cert])
            if prev is not None:
                assert np.all((k <= prev[0]) | bad | prev[1])
            prev = k, bad
            for g, I in group.items():
                for j, r in enumerate(RULES):
                    for budget in range(b.m+1):
                        reach(d.board, cap, g, r, len(I), b.m, budget, int(np.sum(k[I, j] <= budget)), int(bad[I, j].sum()))
                for a, c in itertools.combinations(range(len(RULES)), 2):
                    t = Counter(pair_state(cert[i, a], cert[i, c]) for i in I)
                    paired(d.board, cap, g, RULES[a], RULES[c], len(I), *(t[k] for k in PAIR_STATES))
            print(f'{d.board}: cap {cap} all {b.n} entrants', flush=True)
    meta['primary_certificates'] = dict(counts)
    dump(p / 'metadata.json', meta)
    run_inverse(p, d, b, q)


def run_inverse(p, d, b, q):
    summary = {}
    entries = []
    with (table(p / 'inverse_frontiers.csv.gz', 'board entrant rule budget first_cap_int cap_points support prev_cap_k replay_margin') as inv,
          table(p / 'ordering_intervals.csv.gz', 'board entrant lo_cap_int hi_cap_int lo_points hi_points state mean_k median_k') as order,
          table(p / 'reversal_by_entrant.csv', 'board domain_max_points entrant did_reverse extended_mean_adv extended_median_adv finite_mean_adv finite_median_adv ' + ' '.join(CATEGORIES)) as per):
        for i in b.matched:
            a, c = inverse(b, i, q)
            supports = verify_inverse(b, i, q, a, c)
            for r, front in [('mean', a), ('median', c)]:
                for k, first in enumerate(front):
                    s, prev, margin = supports[r, first]
                    inv(d.board, d.ids[i], r, k, int(first) if first <= q else None,
                        100*int(first)/q if first <= q else None, support_str(d, s), prev, margin)
            changes = intervals(a, c, q)
            for lo, hi, state, km, kd in changes:
                order(d.board, d.ids[i], lo, hi, 100*lo/q, 100*hi/q, state, km, kd)
            entries.append((i, changes))
        for points in (20, 100):
            cut = lattice_cap(points, q)
            total = Counter()
            for i, changes in entries:
                states = {state for lo, hi, state, _, _ in changes if lo <= cut}
                mean_adv = bool({'mean_only', 'mean_fewer'} & states)
                median_adv = bool({'median_only', 'median_fewer'} & states)
                stats = {'did_reverse': mean_adv and median_adv, 'extended_mean_adv': mean_adv,
                         'extended_median_adv': median_adv, 'finite_mean_adv': 'mean_fewer' in states,
                         'finite_median_adv': 'median_fewer' in states,
                         **{s: s in states for s in CATEGORIES}}
                per(d.board, points, d.ids[i], *[int(v) for v in stats.values()])
                total.update(stats)
                total['finite_both_directions'] += ('mean_fewer' in states and 'median_fewer' in states)
            summary[str(points)] = {'n': len(b.matched), **total}
    dump(p / 'reversals.json', summary)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=('primary', 'sensitivity', 'targeting'))
    p.add_argument('board', choices=('helm', 'openllm'))
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    d, meta = load(args.inputs, args.board)
    dest = args.output / args.board
    if args.mode == 'primary':
        run_primary(dest, d, meta, Q)
    elif args.mode == 'sensitivity':
        from .sensitivity import run_sensitivity
        run_sensitivity(dest, d, Q)
    elif args.mode == 'targeting':
        from .targeting import run_targeting
        run_targeting(dest, d, Q)


if __name__ == '__main__':
    main()