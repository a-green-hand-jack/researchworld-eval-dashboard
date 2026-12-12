"""Record the leaf subsets that r1_r4_ollb_sub.py draws for R4, so that the m-experiment (m_bstar.py) runs on the same draws.

The R4 subsets come from one random stream (seed 20261129) that also feeds the R1 bootstraps, so the subsets cannot be
redrawn on their own. This script runs r1_r4_ollb_sub.main() with the module's generator wrapped in a recorder: every
choice of a subset is stored, and the generator is otherwise unchanged. The R1 and R4 outputs are rewritten by that run;
they are identical to the committed ones (checked with git), which confirms the replay.
Writes results/ollb_sub_r4_draws.csv: one row per (budget, m, draw), with the leaf columns of the subset.

Run: python3 ollb_sub_draws.py  (needs results/ollb_sub_bstar.csv; about 40 s)
"""
import csv
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import r1_r4_ollb_sub as R  # noqa: E402

SEED = 20261129


class Recorder:
    """The module's generator, with each subset draw (a choice without replacement) kept in order."""

    def __init__(self, rng):
        self.rng = rng
        self.subsets = []

    def choice(self, a, size=None, replace=True):
        out = self.rng.choice(a, size=size, replace=replace)
        if not replace:
            self.subsets.append(np.sort(out))
        return out

    def integers(self, *args, **kwargs):
        return self.rng.integers(*args, **kwargs)


def main():
    rec = Recorder(np.random.default_rng(SEED))
    R.RNG = rec
    sys.argv = [sys.argv[0], "--draws", "40", "--top", "30"]
    R.main()
    # R4 draws the subsets per budget in the order of M_GRID (each with args.draws draws); the full board is not drawn
    budgets = ["pre-registered", "median-rule"]
    per_budget = len(R.M_GRID) * 40
    assert len(rec.subsets) == per_budget * len(budgets), (len(rec.subsets), per_budget)
    out = os.path.join(HERE, "results", "ollb_sub_r4_draws.csv")
    with open(out, "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(["budget", "m", "draw", "cols"])
        i = 0
        for label in budgets:
            for m in R.M_GRID:
                for dr in range(40):
                    wr.writerow([label, m, dr, " ".join(str(int(c)) for c in rec.subsets[i])])
                    assert len(rec.subsets[i]) == m
                    i += 1
    print("wrote", out, "with", i, "subsets")


if __name__ == "__main__":
    main()
