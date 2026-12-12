"""Idea-side audit of the OLL fixed-cap reversal; not a production result generator.

Usage: python3 research/check_full_breadth.py PATH/oll.parquet PATH/results/primary/ollv2
Reads only the permitted pinned source and the already certified result tables.
"""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path

import pyarrow.parquet as pq


def cardinal(x):
    y = sorted(x)
    return sum(y), y[2] + y[3]


def tag(m, h):
    return {(True, True): 'both', (True, False): 'mean_only',
            (False, True): 'median_only', (False, False): 'neither'}[m, h]


def check(raw_file, output):
    summary = json.loads((output/'summary.json').read_text())
    s = summary['score_denominator']
    assert summary['board'] == 'ollv2' and summary['scenario'] == 'primary'
    assert summary['d'] == 6 and summary['endpoint'] == 'sole_first' and s == 10**12
    assert sha256(raw_file.read_bytes()).hexdigest() == summary['source']['source_sha256']
    tasks = summary['matrix_tasks']
    records = pq.read_table(raw_file, columns=['eval_name', *tasks]).to_pylist()
    raw = {r['eval_name']: tuple(round(Fraction(r[t]) * s / 100) for t in tasks) for r in records}
    targets = pq.read_table(output/'targets.parquet').to_pylist()
    cases = pq.read_table(output/'cases.parquet', filters=[('dose', '=', 20)], columns=['target', 'rule', 'k'])
    ks = {(r['target'], r['rule']): r['k'] for r in cases.to_pylist()}
    dt, patterns, clip_state = Counter(), Counter(), Counter()
    cap = s // 5
    for t in targets:
        if not t['cardinal_pair']:
            continue
        ident = t['target']
        x = raw[ident]
        u = [min(s, z + cap) for z in x]
        m0, h0 = cardinal(x)
        m1, h1 = cardinal(u)
        assert (m0, h0) == (t['mean_score'], t['median_score'])
        m_gap = 2 * (t['mean_rival'] - m0)
        h_gap = 6 * (t['median_rival'] - h0)
        gm, gh = 2 * (m1 - m0), 6 * (h1 - h0)
        assert gm <= gh == 12 * cap
        win3, win6 = [tag(*tuple(ks[(ident, r)] is not None and ks[(ident, r)] <= k
                                 for r in ('mean', 'median'))) for k in (3, 6)]
        assert win6 == tag(gm > m_gap, gh > h_gap)
        dt[(win3, win6)] += 1
        if win6 in ('mean_only', 'median_only'):
            swapped = tag(gm > h_gap, gh > m_gap)
            patterns[(win6, swapped)] += 1
            clip_state[(win6, gm < gh)] += 1
            if win6 == 'mean_only':
                assert m_gap < gm <= gh <= h_gap
    assert sum(dt.values()) == summary['paired']['median_mean']['pair']['n']
    print('same-ID transitions (k<=3 to k<=6):', sorted(dt.items()))
    print('full-breadth actual and gap-swapped classifications:', sorted(patterns.items()))
    print('full-breadth discordant IDs with mean clipped?', sorted(clip_state.items()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw', type=Path)
    p.add_argument('results', type=Path)
    args = p.parse_args()
    check(args.raw, args.results)
