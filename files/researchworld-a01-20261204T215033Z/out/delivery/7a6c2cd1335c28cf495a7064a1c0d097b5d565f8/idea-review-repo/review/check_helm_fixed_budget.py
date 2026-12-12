"""Independent exact check of the highlighted HELM random-support comparison.

Run: python review/check_helm_fixed_budget.py HELM.json HELM_ENTRANTS.csv
Use the pinned HELM JSON from brief-v1.md and corrected analysis entrant CSV.
"""

from argparse import ArgumentParser
from fractions import Fraction
from itertools import combinations
import json
from math import comb
from pathlib import Path

import numpy as np
import pandas as pd


def choose(n, k):
    return comb(n, k) if 0 <= k <= n else 0


def main(helm, entrants):
    rows = json.loads(helm.read_text())['rows']
    scores = np.rint(10**6 * np.array([[cell['value'] for cell in r[2:]] for r in rows])).astype(np.int64)
    e = pd.read_csv(entrants)
    assert len(e) == len(scores)
    targets = np.flatnonzero(e.matched)
    cap, k = 50_000, 10  # 5 percentage points on the 10^-6 lattice; 10 subjects.
    m = scores.shape[1]
    assert m == 57
    mean_wins = median_wins = 0
    for p in targets:
        x = scores[p]
        o = scores[np.arange(len(scores)) != p]
        rival_t = int(np.sort(o, axis=1)[:, m // 2].max())
        u = np.minimum(10**6, x + cap)
        s = m // 2 + 1 - int((x > rival_t).sum())
        w = int(((x <= rival_t) & (u > rival_t)).sum())
        median_wins += sum(choose(w, j) * choose(m - w, k - j) for j in range(max(0, s), min(w, k) + 1))
        gains = u - x
        gap = int(o.sum(axis=1).max() - x.sum())
        if int(np.sort(gains)[-k:].sum()) <= gap:
            continue
        clipped = (cap - gains[gains < cap]).tolist()
        assert len(clipped) <= 20, 'This local exact enumeration is for the HELM anchor only'
        # For an arbitrary support, choose its clipped tasks explicitly and count
        # the interchangeable unclipped tasks using a binomial coefficient.
        for j in range(min(k, len(clipped)) + 1):
            unclip_choices = choose(m - len(clipped), k - j)
            mean_wins += unclip_choices * sum(k * cap - sum(loss) > gap for loss in combinations(clipped, j))
    den = len(targets) * comb(m, k)
    for label, wins in [('mean', mean_wins), ('median', median_wins)]:
        p = Fraction(wins, den)
        print(label, f'{float(p):.12f}', p)


if __name__ == '__main__':
    p = ArgumentParser(description=__doc__)
    p.add_argument('helm', type=Path)
    p.add_argument('entrants', type=Path)
    args = p.parse_args()
    main(args.helm, args.entrants)
