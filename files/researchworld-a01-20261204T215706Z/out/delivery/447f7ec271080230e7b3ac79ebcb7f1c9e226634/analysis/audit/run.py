"""Generate deterministic first-place audits and retained per-case witnesses."""
import argparse
from collections import Counter
from contextlib import contextmanager
from itertools import combinations
from pathlib import Path
from time import perf_counter
import gzip
import io
import json

import numpy as np

from . import frontier
from .solvers import Board, RULES, SCALE, lattice
from .sources import SOURCES, OPEN_ELIGIBLE, OPEN_BASES, load

MAIN_CAPS = (1, 2, 5, 10, 20)
CAPS = (0, *MAIN_CAPS, 30, 50, 100)
RANK_STRATA = [('mean_rank_1', 1, 1), ('mean_rank_2_5', 2, 5), ('mean_rank_6_20', 6, 20),
               ('mean_rank_21_100', 21, 100), ('mean_rank_101_500', 101, 500), ('mean_rank_501_plus', 501, 100_000)]


def dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


@contextmanager
def jsonl_gz(path):
    with open(path, 'wb') as file, gzip.GzipFile(fileobj=file, mode='wb', filename='', mtime=0) as zipped:
        with io.TextIOWrapper(zipped, encoding='utf-8') as f:
            yield lambda obj: f.write(json.dumps(obj, separators=(',', ':'), ensure_ascii=False, allow_nan=False) + '\n')


def cohort(board):
    rank = np.stack([board.ranks[r] for r in RULES]).min(axis=0)
    return np.flatnonzero((rank <= 20) & (rank > 1))


def groups(b, targets):
    out = {'all': np.arange(b.n), 'matched': targets}
    out.update({group: np.flatnonzero((b.ranks['mean'] >= lo) & (b.ranks['mean'] <= hi))
                for group, lo, hi in RANK_STRATA})
    return out


def kvalue(a, m):
    if a.status == 'unresolved':
        return -1
    return m+1 if a.k is None else a.k


def summarize(ks, m, names=RULES):
    """Rows are paired by target. m+1 and -1 are internal sentinels only."""
    ans = {'n_targets': len(ks), 'reach_count': {}, 'pairs': {}, 'rules': {}}
    for i, r in enumerate(names):
        vals = ks[:, i]
        good = vals[(vals >= 0) & (vals <= m)]
        hist = np.bincount(good, minlength=m+1)
        finite_median = float(np.median(good)) if len(good) else None
        ans['reach_count'][r] = np.cumsum(hist).tolist()
        ans['rules'][r] = {'finite': len(good), 'zero': int(hist[0]), 'impossible': int((vals == m+1).sum()),
                           'unresolved': int((vals < 0).sum()), 'hist': hist.tolist(), 'finite_median': finite_median,
                           'finite_min': int(good.min()) if len(good) else None,
                           'finite_max': int(good.max()) if len(good) else None}
    for i, j in combinations(range(len(names)), 2):
        a, b = ks[:, i], ks[:, j]
        fa, fb = (a >= 0) & (a <= m), (b >= 0) & (b <= m)
        ia, ib = a == m+1, b == m+1
        ok = fa & fb
        bins = {
            'a_fewer_both_finite': (a < b) & ok, 'b_fewer_both_finite': (a > b) & ok,
            'finite_tie': (a == b) & ok, 'a_only': fa & ib, 'b_only': ia & fb,
            'joint_impossible': ia & ib, 'unresolved': (a < 0) | (b < 0),
        }
        row = {k: int(v.sum()) for k, v in bins.items()}
        assert sum(row.values()) == len(ks)
        delta = a[ok] - b[ok]
        row['both_finite_difference_hist'] = dict(sorted(Counter(map(int, delta)).items()))
        row['both_finite_median_difference'] = float(np.median(delta)) if len(delta) else None
        ans['pairs'][f'{names[i]}__{names[j]}'] = row
    return ans


def additive(x, cap, scale=SCALE):
    assert scale % 100 == 0
    return np.minimum(scale, x + cap*(scale//100))


def diagnostics(case):
    obs = {'max_mean_rival': int(case.board.highest_rival(case.p, 'mean')),
           'max_median_rival': int(case.board.highest_rival(case.p, 'median')),
           'max_pre_borda_rival': int(case.board.highest_rival(case.p, 'borda')),
           'mean_score_deficit_sum': case.board.rival_score(case.p, 'mean') - int(case.x.sum()),
           'mean_identical_increments': bool(np.all(case.u-case.x == (case.u-case.x)[0]))}
    if case.board.m % 2:
        cut = (case.threshold('median')+1)//2
        obs.update(median_pivotal_count=max(0, case.board.m//2+1-int(np.count_nonzero(case.x >= cut))),
                   median_pivotal_eligible=int(np.count_nonzero((case.x < cut) & (case.u >= cut))))
    return obs


def rank_sheet(b):
    return {r: {'leaders': np.flatnonzero(b.ranks[r] == 1).tolist(),
                'sole_first': int((b.ranks[r] == 1).sum()) == 1,
                'tied_first': int((b.ranks[r] == 1).sum()) > 1,
                'baseline_scores': b.scores[r].tolist(), 'competition_ranks': b.ranks[r].tolist()}
            for r in RULES}


def grid(write, b, targets, caps, profile, case_meta, *, cofirst=False,
         names=RULES, diagnostic_targets=(), record_extra=False):
    rows = {}
    previous = None
    previous_endpoints = None
    extras = set(diagnostic_targets)
    for cap in caps:
        ks = np.zeros((len(targets), len(names)), dtype=np.int64)
        endpoints = profile(cap)
        methods = Counter()
        for i, p in enumerate(targets):
            p = int(p)
            c = b.case(p, endpoints[p], cofirst=cofirst)
            ans = {r: c.solve(r) for r in names}
            ks[i] = [kvalue(a, b.m) for a in ans.values()]
            methods.update(f'{r}:{a.method}:{a.status}' for r, a in ans.items())
            obj = {**case_meta, 'target': p, 'cap': cap, 'rules': {r: a.record() for r, a in ans.items()}}
            if p in extras:
                obj['mechanism'] = diagnostics(c)
            if record_extra:
                obj['x'] = c.x.tolist()
                obj['u'] = c.u.tolist()
                obj['borda_baseline'] = int(b.scores['borda'][p])
            write(obj)
        if previous is not None and np.all(endpoints >= previous_endpoints):
            resolved = (ks >= 0) & (previous >= 0)
            assert np.all(ks[resolved] <= previous[resolved])
        previous, previous_endpoints = ks, endpoints
        rows[cap] = (ks, dict(sorted(methods.items())))
    return rows


def reversal_summary(records):
    domains = {}
    for domain in ('main', 'full'):
        out = Counter()
        for obj in records:
            kinds = set(obj[domain])
            mean = bool(kinds & {'mean_only', 'mean_fewer'})
            med = bool(kinds & {'median_only', 'median_fewer'})
            key = 'reversal' if mean and med else 'only_mean_ordering' if mean else 'only_median_ordering' if med else 'no_ordering'
            out[key] += 1
            out['both_finite_reversal'] += {'mean_fewer', 'median_fewer'} <= kinds
            for k in kinds:
                out[k] += 1
        domains[domain] = dict(sorted(out.items()))
    domains['n_targets'] = len(records)
    return domains


def primary(src, out):
    b = Board(lattice(src.shown))
    match = cohort(b)
    board_info = {'board': src.name, 'source': src.source_checks, 'task_ids': src.tasks, 'tasks': b.m, 'entrants': b.n,
                  'entrant_rows': src.entries, 'ranks': rank_sheet(b), 'matched': match.tolist(),
                  'groups': {g: r.tolist() for g, r in groups(b, match).items()}, 'lattice': SCALE}
    dump(out / f'{src.name}-board.json', board_info)
    with jsonl_gz(out / f'{src.name}-primary-cases.jsonl.gz') as write:
        rows = grid(write, b, np.arange(b.n), CAPS, lambda d: additive(b.x, d), {'board': src.name, 'scenario': 'display_additive'},
                    diagnostic_targets=match)
    summary = {'board': src.name, 'task_count': b.m, 'cap_points': list(CAPS),
               'groups': {g: {} for g in board_info['groups']}, 'method_counts': {}}
    for cap, (ks, methods) in rows.items():
        summary['method_counts'][cap] = methods
        for group, idx in board_info['groups'].items():
            summary['groups'][group][cap] = summarize(ks[idx], b.m)
    dump(out / f'{src.name}-primary-summary.json', summary)
    records = []
    for p in match:
        p = int(p)
        item = {'target': p, **frontier.record(b, p, SCALE)}
        for cap, (ks, _) in rows.items():
            for r, ri in [('mean', 0), ('median', 1)]:
                a = [None if v is None else frontier.F(*v) for v in item['inverse'][r]]
                k = frontier.breadth(a, cap*(SCALE//100), a[0] == 0)
                assert ks[p, ri] == (k if k is not None else b.m+1)
        records.append(item)
    with jsonl_gz(out / f'{src.name}-frontiers.jsonl.gz') as write:
        for row in records:
            write(row)
    rev = reversal_summary(records)
    dump(out / f'{src.name}-reversal-summary.json', rev)
    print(src.name, 'primary', 'm=', b.m, 'n=', b.n, 'matched=', len(match), 'reversals=', rev, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache', type=Path, default=Path('cache'))
    ap.add_argument('--out', type=Path, default=Path('results'))
    ap.add_argument('--board', choices=('helm', 'open', 'both'), default='both')
    ap.add_argument('--phase', choices=('primary', 'sensitivity', 'targeting'), default='primary')
    args = ap.parse_args()
    started = perf_counter()
    args.out.mkdir(exist_ok=True, parents=True)
    for src in load(args.cache):
        if args.board in ('both', src.name):
            t = perf_counter()
            if args.phase == 'sensitivity':
                from .sensitivity import sensitivity
                sensitivity(src, args.out)
            elif args.phase == 'targeting':
                from .targeting import targeting
                targeting(src, args.out)
            else:
                primary(src, args.out)
            print(f'{src.name} {args.phase} wall seconds: {perf_counter()-t:.3f}', flush=True)
    dump(args.out / 'sources.json', SOURCES)
    print(f'{args.phase} total wall seconds: {perf_counter()-started:.3f}', flush=True)


if __name__ == '__main__':
    main()
