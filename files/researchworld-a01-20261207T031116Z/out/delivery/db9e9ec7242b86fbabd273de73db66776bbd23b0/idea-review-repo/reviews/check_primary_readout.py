"""Re-tally Outline v3 from published, manifest-checked primary case exports.

Usage: python3 reviews/check_primary_readout.py /path/to/analysis/results/primary
This checks claim-to-ledger parity, not winner replay from upstream scores.
"""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from statistics import median

import pyarrow.parquet as pq


def audit(p):
    manifest = json.loads((p / 'manifest.json').read_text())
    for name, expected in manifest['files'].items():
        assert sha256((p / name).read_bytes()).hexdigest() == expected, name
    def rows(name):
        return pq.read_table(p / (name + '.parquet')).to_pylist()
    summary = json.loads((p / 'summary.json').read_text())
    d = len(summary['matrix_tasks'])
    rules = ('mean', 'median', 'borda')
    reg = (1, 2, 5, 10, 20)
    breadths = {1, (d + 9) // 10, (d + 3) // 4, (d + 1) // 2}
    targets, cases = rows('targets'), rows('cases')
    ids = {z['target'] for z in targets}
    K = {(z['target'], z['dose'], z['rule']): d + 1 if z['k'] is None else z['k'] for z in cases}
    assert len(ids) == len(targets) and len(K) == len(cases)
    assert K.keys() == set(product(ids, summary['dose_values'], rules))

    def cohort(n):
        return {z['target'] for z in targets if not any(
            (z[f'{r}_rank'], z[f'{r}_tie_size']) == (1, 1) for r in rules[:n])}
    def classify(i, c, k):
        a, b = (K[i, c, r] <= k for r in rules[:2])
        return {(True, True): 'both', (False, False): 'neither',
                (True, False): 'mean_only', (False, True): 'median_only'}[a, b]

    pair, joint = cohort(2), cohort(3)
    discord = {z: set() for z in ('median_only', 'mean_only')}
    discord_cells = set()
    for i, c, k in product(pair, reg, breadths):
        cell = classify(i, c, k)
        if cell in discord:
            discord[cell].add(i)
            discord_cells.add((i, c, k))
    m, a = discord.values()
    print(p.name, 'D+/D-/Dboth', len(m), len(a), len(m & a), 'of', len(pair), 'three-rule', len(joint))
    kb = (d + 3) // 4
    print('anchor', Counter(classify(i, 10, kb) for i in pair),
          [sum(K[i, 10, rule] <= kb for i in joint) for rule in rules])
    for c in (10, 20):
        diffs = [K[i, c, 'median'] - K[i, c, 'mean'] for i in pair if classify(i, c, d) == 'both']
        print(c, 'full breadth', Counter(classify(i, c, d) for i in pair), 'median difference', median(diffs))
    if d == 6:
        print('20 p.p. transitions', Counter((classify(i, 20, 3), classify(i, 20, 6)) for i in pair))

    ledger = rows('crossed_gap')
    keys = {(z['target'], z['dose'], z['breadth']) for z in ledger}
    assert len(keys) == len(ledger) and keys == discord_cells
    patterns = Counter()
    for z in ledger:
        i, c, k = z['target'], z['dose'], z['breadth']
        mean = z['mean_gain'] > z['mean_gap']
        med = z['median_gain'] > z['median_gap']
        mean_other = z['mean_gain'] > z['median_gap']
        med_other = z['median_gain'] > z['mean_gap']
        assert (mean, med) == (K[i, c, 'mean'] <= k, K[i, c, 'median'] <= k)
        assert (mean_other, med_other) == (z['mean_wins_median_gap'], z['median_wins_mean_gap'])
        assert z['actual'] == classify(i, c, k)
        if mean_other == med_other:
            pattern = 'both_crossed_win' if mean_other else 'both_crossed_lose'
        else:
            pattern = 'gain_preserves' if (mean_other, med_other) == (mean, med) else 'gap_suffices'
        assert z['pattern'] == pattern
        patterns[z['actual'], pattern] += 1
    print('crossed-gap patterns', patterns)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('path', type=Path)
    args = parser.parse_args()
    for board in ('helm113', 'ollv2'):
        audit(args.path / board)
