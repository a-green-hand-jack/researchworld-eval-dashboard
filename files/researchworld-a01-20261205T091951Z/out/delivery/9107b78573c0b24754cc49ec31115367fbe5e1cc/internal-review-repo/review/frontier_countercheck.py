"""Referee calculations on the public-score cache and offered case ledgers.

Run with PYTHONPATH=<release checkout>/analysis, then give the acquired cache
and repository's analysis/results path. Reuses the score parser, not the
frontier, classification, ranking, cut or aggregation implementations.
"""
import gzip
import json
from collections import Counter
from fractions import Fraction as F
from itertools import combinations
from math import lcm
from pathlib import Path
from statistics import median
import sys

from audit.sources import helm, hf


def cases(path):
    with gzip.open(path, 'rt') as f:
        return {r['id']: r for r in map(json.loads, f)}


def classify(pairs, cap):
    # The boundary of a nonfinite frontier is above the largest allowed cap.
    a = b = any_win = False
    for u, v in pairs:
        a |= u < v and u <= cap
        b |= v < u and v <= cap
        any_win |= min(u, v) <= cap
    return ('reversal' if a and b else 'mean_only' if a else 'median_only' if b
            else 'equal_nonempty' if any_win else 'both_empty')


def best_even(x, y):
    """Integer units: sum of the top attainable two-middle scores for <=k moves."""
    best = []
    for k in range(len(x) + 1):
        v = max(sum(sorted(y[j] if j in s else x[j] for j in range(len(x)))[2:4])
                for s in combinations(range(len(x)), k))
        best.append(v)
    assert best == sorted(best)
    return best


def panel(loader, cache, out):
    p = loader(cache)
    n = len(p.rows)
    m = len(p.tasks)
    margin = F(1, 1000)
    means = {i: sum(x)/m for i, x in p.rows.items()}
    medians = {i: median(x) for i, x in p.rows.items()}
    limits = max(means.values()), max(medians.values())
    ranks = {}
    for pos, score in enumerate(sorted(means.values(), reverse=True), 1):
        ranks.setdefault(score, pos)
    targets = {i for i in p.rows if means[i] < limits[0] and medians[i] < limits[1]}
    near = {i for i in targets if ranks[means[i]] <= (n+9)//10}
    delivered = cases(out/'primary'/f'{p.name}-cases.jsonl.gz')
    matched = cases(out/'mechanism'/f'{p.name}-mechanism-cases.jsonl.gz')
    assert targets == delivered.keys() == matched.keys()
    assert near == {i for i in delivered if delivered[i]['near_top']}
    cuts = [F(s,100) for s in (2, 5, 10, 20)]
    ks = sorted({1, (m+9)//10, (m+3)//4, (m+1)//2, m})
    # All computations at cuts use integer units exactly representing source and limits.
    scale = lcm(*(s.denominator for x in p.rows.values() for s in x),
                *(s.denominator for s in cuts + list(limits) + [margin]))
    thresholds = [tuple(int((l+h)*scale) for l in limits) for h in (margin, F(0))]
    infinity = F(2)
    stats = {g: Counter() for g in ('full', 'near')}
    wins_by_cut = {g: Counter() for g in stats}
    ends = [[] for _ in range(2)]
    transitions = Counter()
    for i, case in delivered.items():
        fa, fb = [[infinity if d is None else F(d) for d in case['fronts'][r]]
                  for r in ('mean', 'median')]
        label = classify(zip(fa, fb), F(1))
        assert label == case['class']
        limited = classify(zip(fa, fb), F(1,5))
        assert limited == matched[i]['descriptive_class_at_cap_at_most_20pp']
        transitions[label, classify(zip(fa, [infinity if d is None else F(d) for d in
                              matched[i]['matched_shortfall']['front_median']]), F(1))] += 1
        for q, series in enumerate((fa, fb)):
            ends[q].append((series[-1]*100, next(k for k, c in enumerate(series) if c<=1)))
        x = tuple(int(s*scale) for s in p.rows[i])
        for g in ('full', 'near') if i in near else ('full',):
            stats[g][('whole',label)] += 1
            stats[g][('bounded',limited)] += 1
        seen = [set(),set()]
        for cap, cut in zip(cuts,case['cuts']):
            assert F(cut['cap_exact']) == cap
            y = tuple(min(scale,a+int(cap*scale)) for a in x)
            # For the mean, use a sum of exactly k increments (skip k=0).
            base = sum(x)
            gain = sorted((b-a for a,b in zip(x,y)),reverse=True)
            ev = best_even(x,y) if m==6 else None
            for e, (tm, tq) in enumerate(thresholds):
                endpoint = ('margin','sole')[e]
                for k in ks:
                    # Strict means >= scaled threshold + 1 for integer sums.
                    tmean = m*tm+e
                    w_mean = base+sum(gain[:k]) >= tmean
                    if ev is not None:
                        w_median = ev[k]>=2*tq+e
                    else:
                        present = sum(a>=tq+e for a in x)
                        reachable = sum(a<tq+e<=b for a,b in zip(x,y))
                        w_median = present+min(k,reachable) >= (m+1)//2
                    for rule, ok in (('mean',w_mean),('median',w_median)):
                        claimed = cut[endpoint][rule]['min_k']
                        assert ok == (claimed is not None and claimed<=k), (i,cap,k,rule,endpoint)
                    for g in ('full', 'near') if i in near else ('full',):
                        wins_by_cut[g][(k, int(100*cap), endpoint, w_mean, w_median)] += 1
                    if w_mean != w_median:
                        seen[e].add('mean' if w_mean else 'median')
        for g in ('full', 'near') if i in near else ('full',):
            if len(seen[0]) == 2 and label == 'reversal':
                stats[g][('grid_both','margin')] += 1
            if 'mean' in seen[0]:
                stats[g][('any_grid_mean','margin')] += 1
            if 'mean' in seen[1]:
                stats[g][('any_grid_mean','sole')] += 1
    print(p.name, 'roster', n, 'paired', len(targets), 'near', len(near))
    print('classes', stats)
    print('effort minima (cap, width)', [tuple(float(median(col)) for col in zip(*a)) for a in ends])
    print('effort signs (cap, width; -1 favors mean)',
          [Counter((a[k]>b[k])-(a[k]<b[k]) for a,b in zip(*ends)) for k in (0,1)])
    print('observed to matched', transitions)
    for k, c in ((1,20), ((m+3)//4,5), ((m+1)//2,10), (m,20)):
        for e in ('margin','sole'):
            print(k, c, e, [wins_by_cut['full'][k,c,e,a,b] for a,b in
                           ((True,True),(True,False),(False,True),(False,False))])


if __name__ == '__main__':
    for load in (helm, hf):
        panel(load, *map(Path,sys.argv[1:]))
