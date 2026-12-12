"""Independent Outline stress test, not the study's result pipeline.

Usage: python review/check_helm_reversal_gate.py HELM.json MMLU-README.md
Use the pinned sources documented in review/brief-v1.md.
"""

from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction as F
import json
from math import lcm
from pathlib import Path

import yaml


def load_scores(helm, card):
    metadata = yaml.safe_load(card.read_text().split('---', 2)[1])
    sizes = {d['config_name']: s['num_examples'] for d in metadata['dataset_info']
             for s in d['splits'] if s['name'] == 'test'}
    rows = json.loads(helm.read_text())['rows']
    counts = []
    scores = []
    subjects = None
    for row in rows:
        these_names = [cell['run_spec_names'][0].split('subject=')[1].split(',')[0]
                       for cell in row[2:]]
        if subjects is None:
            subjects = these_names
        assert these_names == subjects
        sizes_j = [sizes[s] for s in these_names]
        xs = [F(str(cell['value'])) for cell in row[2:]]
        ns = [round(x * n) for x, n in zip(xs, sizes_j)]
        assert all(abs(x * n - c) < F(1, 10**10) for x, n, c in zip(xs, sizes_j, ns))
        counts.append(ns)
        scores.append([F(c, n) for c, n in zip(ns, sizes_j)])
    return counts, scores, sizes_j


def infimum(headrooms, k, gap):
    """Infimum of delta for strict win; None means no strict win ever."""
    headrooms = headrooms[:k]
    if sum(headrooms) <= gap:
        return None
    residual = gap
    for j, h in enumerate(reversed(headrooms)):
        remaining = k - j
        if residual <= remaining * h:
            return residual / remaining
        residual -= h
    raise AssertionError('checked full-cap feasibility')


def check(helm, card):
    counts, scores, sizes = load_scores(helm, card)
    m = len(scores[0])
    assert m % 2 == 1
    mids = [sorted(row)[m // 2] for row in scores]
    totals = list(map(sum, scores))
    # Doubled pairwise credits, exact because all answers share subject test sizes.
    borda2 = [sum((a >= b) + (a > b) for j, other in enumerate(counts) if i != j
                  for a, b in zip(row, other))
              for i, row in enumerate(counts)]
    cohort = [i for i in range(len(scores)) if 1 < min(
        1 + sum(x > arr[i] for x in arr) for arr in (mids, totals, borda2)) <= 20]
    for U in (F(1, 5), F(1)):
        labels = Counter()
        whole = Counter()
        transitions = Counter()
        grid = sorted({F(q, n) for n in sizes for q in range(int(U * n) + 1)} | {U})
        unit = lcm(*sizes)
        weights = [unit // n for n in sizes]
        add = [[int(n * d) for n in sizes] for d in grid]
        t = max(mids)
        finite_width = []
        for i in cohort:
            row = scores[i]
            s = (m + 1) // 2 - sum(x > t for x in row)
            a = sorted(t - x for x in row if x <= t)[s - 1] if t < 1 else None
            hs = sorted((1 - x for x in row), reverse=True)
            inv = [infimum(hs, k, max(totals) - totals[i]) for k in range(m + 1)]
            cuts = sorted({F(0), U} | {x for x in [a, *inv] if x is not None and 0 < x < U})
            directions = set()
            finite_directions = set()

            def state(delta):
                mean = next((k for k, b in enumerate(inv) if b is not None and delta > b), m + 1)
                med = s if a is not None and delta > a else m + 1
                return (mean > med) - (mean < med), max(mean, med) <= m

            # Respect strict thresholds at each cut. Interval midpoints are exact witnesses.
            for delta in cuts + [(l + r) / 2 for l, r in zip(cuts, cuts[1:])]:
                sign, both_finite = state(delta)
                directions.add(sign)
                if both_finite:
                    finite_directions.add(sign)
            relaxed_label = label(directions, finite_directions)
            labels[relaxed_label] += 1

            # All possible endpoint changes in the whole-answer response occur
            # at breakpoints q/N, and are attained there (unlike strict
            # continuous score crossing thresholds).
            reach = set()
            finite = set()
            gap = int((max(totals) - totals[i]) * unit)
            headroom = [n - c for n, c in zip(sizes, counts[i])]
            required = [int(t * n) + 1 - c for n, c in zip(sizes, counts[i])]
            pivotal = [(j, need) for j, need in enumerate(required) if 0 < need <= headroom[j]]
            for extra in add:
                gain = sorted((min(a, h) * w for a, h, w in zip(extra, headroom, weights)), reverse=True)
                so_far = 0
                mean = m + 1
                for k, g in enumerate(gain, 1):
                    so_far += g
                    if so_far > gap:
                        mean = k
                        break
                med = s if sum(extra[j] >= need for j, need in pivotal) >= s else m + 1
                sign = (mean > med) - (mean < med)
                reach.add(sign)
                if max(mean, med) <= m:
                    finite.add(sign)
            whole_label = label(reach, finite)
            whole[whole_label] += 1
            transitions[relaxed_label, whole_label] += 1
            widths = {d: F(0) for d in (-1, 1)}
            for l, r in zip(cuts, cuts[1:]):
                sign, both_finite = state((l + r) / 2)
                if sign and both_finite:
                    widths[sign] += r - l
            if all(widths.values()):
                finite_width.append(min(widths.values()))
        print(f'Continuous strict cap domain [0, {100 * U}] pp; {len(cohort)} targets')
        print(dict(labels))
        print('smallest total width of weaker finite sign across finite reversers (pp):',
              float(100 * min(finite_width)) if finite_width else 'N/A')
        print(f'Whole-answer sensitivity ({len(grid)} exact cap breakpoints including endpoints):')
        print(dict(whole))
        print('Cohort transitions (relaxed, whole-answer):', dict(transitions))


def label(directions, finite_directions):
    if {-1, 1} <= finite_directions:
        return 'both signs with both rules finite'
    if {-1, 1} <= directions:
        return 'both signs, at least one needs one-sided reachability'
    return 'no reversal'


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('helm', type=Path)
    p.add_argument('card', type=Path)
    a = p.parse_args()
    check(a.helm, a.card)
