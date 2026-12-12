"""Run both pinned-board additive audits; emit checked per-case data and exact summaries."""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
from collections import Counter
from contextlib import contextmanager
from itertools import combinations
from pathlib import Path

import numpy as np

from .data import SOURCES, load
from .inverse import entrant as inverse_entrant
from .solvers import RULES, SCALE, Board, quantize, solve

BOARDS = ('helm', 'open_llm')
MAIN_CAPS = (1, 2, 5, 10, 20)
CAPS = (0, *MAIN_CAPS, 30, 50, 100)


def matched_cohort(board):
    ranks = np.array([board.ranks[r] for r in RULES])
    return np.flatnonzero((ranks.min(axis=0) <= 20) & (ranks.min(axis=0) != 1))


def case_fields(case):
    return {'k': case.k, 'status': case.status, 'method': case.method,
            'support': None if case.support is None else sorted(case.support.tolist()),
            'margin': case.margin, 'lower': case.lower, 'upper': case.upper, 'incumbent': case.incumbent,
            'solver_dual': case.dual, 'solver_nodes': case.nodes}


@contextmanager
def jsonl(path):
    # Explicit gzip header for byte-for-byte regeneration.
    with path.open('wb') as f, gzip.GzipFile(filename='', fileobj=f, mode='wb', mtime=0) as z, \
            io.TextIOWrapper(z, encoding='utf-8', newline='\n') as w:
        yield lambda obj: w.write(json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n')


def read_jsonl(path):
    with gzip.open(path, 'rt', encoding='utf-8') as f:
        yield from map(json.loads, f)


def write_json(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def write_csv(path, rows):
    data = iter(rows)
    first = next(data)
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, list(first), lineterminator='\n')
        w.writeheader()
        w.writerow(first)
        w.writerows(data)


def paired(a, b, m):
    fa, fb = a <= m, b <= m
    ans = {'a_only': np.count_nonzero(fa & ~fb), 'b_only': np.count_nonzero(fb & ~fa),
           'a_fewer': np.count_nonzero(fa & fb & (a < b)), 'b_fewer': np.count_nonzero(fa & fb & (b < a)),
           'tie_finite': np.count_nonzero(fa & fb & (a == b)), 'tie_unreachable': np.count_nonzero(~fa & ~fb)}
    if sum(ans.values()) != len(a):
        raise AssertionError('paired partition failed')
    return ans


def summarize(board_id, board, matched, budgets, caps, out):
    strata = {'matched': matched, 'all': np.arange(board.n)}
    mr = board.ranks['mean']
    for name, a, b in [('mean_rank_1', 1, 1), ('mean_rank_2_5', 2, 5), ('mean_rank_6_20', 6, 20),
                       ('mean_rank_21_100', 21, 100), ('mean_rank_101_plus', 101, board.n)]:
        idx = np.flatnonzero((a <= mr) & (mr <= b))
        if len(idx):
            strata[name] = idx
    rows, curves = [], []
    for c, cap in enumerate(caps):
        for name, idx in strata.items():
            for i, j in combinations(range(len(RULES)), 2):
                rows.append(dict(board=board_id, cap=cap, stratum=name, n=len(idx), m=board.m,
                                 rule_a=RULES[i], rule_b=RULES[j], **paired(budgets[c, idx, i], budgets[c, idx, j], board.m)))
            for i, rule in enumerate(RULES):
                ks = budgets[c, idx, i]
                wins = np.bincount(ks, minlength=board.m + 2).cumsum()
                for k in range(board.m + 1):
                    curves.append(dict(board=board_id, cap=cap, stratum=name, n=len(idx), m=board.m,
                                       rule=rule, k=k, reachable=int(wins[k])))
    write_csv(out / 'paired.csv', rows)
    write_csv(out / 'curves.csv', curves)


def primary(inputs, data_id, out, q=SCALE):
    data = load(inputs, data_id)
    board = Board(quantize(data.scores, q))
    out.mkdir(parents=True, exist_ok=True)
    matched = matched_cohort(board)
    match_set = set(matched)
    leaders = {r: [data.ids[i] for i in np.flatnonzero(board.ranks[r] == 1)] for r in RULES}
    with jsonl(out / 'entrants.jsonl.gz') as emit:
        for p, rec in enumerate(data.records):
            emit({'board': data_id, **rec, 'matched': p in match_set,
                  'ranks': {r: int(board.ranks[r][p]) for r in RULES},
                  'top_rival': {r: data.ids[board.best_rival[r][p]] for r in RULES}})
    budgets = np.full((len(CAPS), board.n, len(RULES)), board.m + 1, np.int64)
    methods = Counter()
    with jsonl(out / 'primary.jsonl.gz') as emit:
        for c, cap in enumerate(CAPS):
            for p, x in enumerate(board.x):
                u = np.minimum(q, x + q * cap // 100)
                for j, rule in enumerate(RULES):
                    case = solve(board, rule, p, u)
                    emit({'board': data_id, 'id': data.ids[p], 'cap': cap, 'rule': rule, **case_fields(case)})
                    methods[(rule, case.method, case.status)] += 1
                    if case.k is not None:
                        budgets[c, p, j] = case.k
            print(f'{data_id} additive cap {cap}: certified {board.n * len(RULES)} cases', flush=True)
    if np.any(budgets[1:] > budgets[:-1]):
        raise AssertionError('cap monotonicity violation')
    for j, r in enumerate(RULES):
        expected = board.ranks[r] == 1 if len(leaders[r]) == 1 else np.zeros(board.n, dtype=bool)
        if not np.array_equal(budgets[0, :, j] == 0, expected) or np.any((budgets[0, :, j] != 0) & (budgets[0, :, j] <= board.m)):
            raise AssertionError('cap 0 did not reproduce sole baseline first')
    summarize(data_id, board, matched, budgets, CAPS, out)
    inversion = {d: Counter() for d in ('0_20', '0_100')}
    with jsonl(out / 'inverse.jsonl.gz') as emit:
        for p in matched:
            res = inverse_entrant(board, int(p), q)
            for c, cap in enumerate(CAPS):
                for j, r in enumerate(('mean', 'median')):
                    want = next((k for k, v in enumerate(res[r]) if v is not None and v <= q * cap // 100), board.m + 1)
                    if want != budgets[c, p, j]:
                        raise AssertionError('inverse-primary mismatch at displayed cap')
            for domain, flags in res['domains'].items():
                inversion[domain].update({flag: int(v) for flag, v in flags.items() if isinstance(v, bool)})
            emit({'board': data_id, 'id': data.ids[p], **res})
    audit = {'board': data_id, **data.info, 'matched_count': len(matched),
             'matched_identity': 'rank <=20 in any of mean/median/Borda, excluding rank 1 in any',
             'leader_ids': leaders, 'leader_counts': {r: len(v) for r, v in leaders.items()},
             'ticks_per_unit': q, 'cap_ticks_per_point': q // 100,
             'strict': True, 'borda_tie_convention': 'doubled pairwise credits, 2 win/1 tie/0 loss',
             'competitor_scope': 'all others on full original roster', 'main_caps_points': list(MAIN_CAPS),
             'all_caps_points': list(CAPS), 'cases': int(np.prod(budgets.shape)),
             'methods': [{'rule': r, 'method': a, 'status': s, 'n': n} for (r, a, s), n in sorted(methods.items())],
             'inverse_counts': inversion}
    write_json(out / 'audit.json', audit)
    print(f"{data_id} complete {audit['cases']} cases, matched={len(matched)}, {inversion}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--inputs', default=Path('inputs-local'), type=Path)
    ap.add_argument('--out', default=Path('analysis/results'), type=Path)
    ap.add_argument('--board', choices=(*BOARDS, 'both'), default='both')
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    write_json(args.out / 'input_manifest.json', {f: dict(url=u, sha256=s) for f, (u, s) in SOURCES.items()})
    for b in BOARDS if args.board == 'both' else (args.board,):
        primary(args.inputs, b, args.out / b)


if __name__ == '__main__':
    main()
