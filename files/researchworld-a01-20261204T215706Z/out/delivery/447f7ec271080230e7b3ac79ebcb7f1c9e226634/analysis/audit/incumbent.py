"""Exploratory cardinal-rule diagnostic with a common rival, not a first-place audit."""
import argparse
from pathlib import Path

import numpy as np

from .frontier import record
from .run import CAPS, additive, cohort, dump, grid, jsonl_gz, reversal_summary, summarize
from .solvers import Board, SCALE, lattice
from .sources import load

CARDINAL = ('mean', 'median')


def incumbent(src, out):
    b = Board(lattice(src.shown))
    match = cohort(b)
    leader, = np.flatnonzero(b.ranks['mean'] == 1)
    leader = int(leader)
    names = ['display'] if src.raw is None else ['display', 'raw']
    obj = {'board': src.name, 'roster': b.n, 'tasks': b.m, 'lattice': SCALE,
           'common_rival_original_index': leader, 'common_rival_id': src.entries[leader]['id'],
           'target_indices': match.tolist(), 'scenarios': {}}
    with jsonl_gz(out / f'{src.name}-fixed-rival-cases.jsonl.gz') as write:
        for name in names:
            x = src.shown if name == 'display' else src.raw
            full = Board(lattice(x))
            full_pair = np.zeros((len(CAPS), len(match), len(CARDINAL)), dtype=np.int64)
            out_pair = np.zeros_like(full_pair)
            records = []
            for i, p in enumerate(match):
                p = int(p)
                rows = full.x[[p, leader]]
                b2 = Board(rows)
                assert b2.n == 2
                scenario = {'board': src.name, 'representation_and_response': name,
                            'target_source_index': p, 'rival_source_index': leader}
                vals = grid(write, b2, np.array([0]), CAPS, lambda d: additive(rows, d), scenario,
                            names=CARDINAL)
                for j, cap in enumerate(CAPS):
                    out_pair[j, i] = vals[cap][0][0]
                    actual = full.case(p, additive(full.x[p], cap))
                    full_pair[j, i] = [(full.m+1 if (k := actual.solve(r).k) is None else k) for r in CARDINAL]
                    assert np.all(out_pair[j, i] <= full_pair[j, i])
                inv = record(b2, 0, SCALE)
                rec = {**scenario, 'inverse_frontier': inv}
                write(rec)
                records.append(inv)
            d = {'paired': {}, 'inverse_summary': reversal_summary(records)}
            for j, cap in enumerate(CAPS):
                d['paired'][cap] = {'vs_common_rival': summarize(out_pair[j], full.m, CARDINAL),
                                    'vs_all': summarize(full_pair[j], full.m, CARDINAL),
                                    'lower_budget_vs_common_rival': dict(zip(CARDINAL, (out_pair[j] < full_pair[j]).sum(axis=0).tolist(), strict=True))}
            obj['scenarios'][name] = d
    dump(out/f'{src.name}-fixed-rival-summary.json', obj)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--cache', default=Path('cache'), type=Path)
    ap.add_argument('--out', default=Path('results/fixed-rival'), type=Path)
    args = ap.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    for src in load(args.cache):
        incumbent(src, args.out)


if __name__ == '__main__':
    main()
