"""Independent design diagnostic only; not a paper result pipeline.

Usage: python review/check_outline_gates.py HELM.json CONTENTS.parquet
Source pins/checksums: review/brief-v1.md. Uses the complete score tables,
strict sole first, display units, and a declared fixed-point comparison grid.
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

TASKS = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
STATES = ("joint failure", "mean only", "median only", "finite mean advantage",
          "finite median advantage", "finite tie")


def first_true(pred, scale):
    if not pred(scale):
        return scale + 1  # sentinel, never admitted into cap domain
    lo, hi = -1, scale
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pred(mid):
            hi = mid
        else:
            lo = mid
    return hi


def central2(x):
    m = x.shape[-1]
    a, b = (m - 1) // 2, m // 2
    part = np.partition(x, (a, b), axis=-1)
    return part[..., a] + part[..., b]


def frontiers(x, gap, rival_med2, scale):
    m = len(x)
    h = np.sort(scale - x)[::-1]
    mean = [first_true(lambda d: np.minimum(h[:k], d).sum() > gap, scale)
            for k in range(m + 1)]
    if m % 2:
        s = (m + 1) // 2 - np.count_nonzero(2 * x > rival_med2)
        a = first_true(lambda d: 2 * np.partition(np.minimum(scale, x + d), m // 2)[m // 2]
                                 > rival_med2, scale)
        med = [a if k >= s else scale + 1 for k in range(m + 1)]
    else:
        assert m == 6, "Enumeration is for the six-task display table only."
        masks = (np.arange(1 << m)[:, None] >> np.arange(m)) & 1
        sizes = masks.sum(axis=1)
        med = []
        for k in range(m + 1):
            q = masks[sizes <= k]
            med.append(first_true(lambda d: np.any(central2(np.minimum(scale, x + q * d)) > rival_med2),
                                  scale))
    return mean, med


def state(mean, med, d):
    ka, kb = sum(a > d for a in mean), sum(a > d for a in med)
    unreachable = len(mean)
    if ka == kb:
        return 0 if ka == unreachable else 5
    if ka == unreachable:
        return 2
    if kb == unreachable:
        return 1
    return 3 if ka < kb else 4


def classify(a, b, limit):
    # Each state is constant until the next inverse-frontier event.
    events = sorted({0, limit + 1} | {d for d in a + b if d <= limit})
    states = {state(a, b, d) for d in events[:-1]}
    finite = {3, 4} <= states
    reversal = bool({1, 3} & states and {2, 4} & states)
    assert not {1, 2} <= states, "An additive cap has only one joint-reachability onset."
    return int(reversal), int(finite)


def board_check(label, scores, scale):
    assert np.isfinite(scores).all() and (scores >= 0).all() and (scores <= 1).all()
    x = np.rint(scores * scale).astype(np.int64)
    aggregate = [x.sum(axis=1), central2(x), (2 * rankdata(x, axis=0)).sum(axis=1)]
    ranks = np.array([rankdata(-v, method="min") for v in aggregate])
    matched = (ranks.min(axis=0) <= 20) & (ranks.min(axis=0) > 1)
    native_challengers = (ranks[0] <= 20) & (ranks[0] > 1)
    print(f"\n{label}: {len(x)} rows; {matched.sum()} matched; "
          f"{(native_challengers & ~matched).sum()} native top-20 challengers excluded due to other-rule rank 1")
    a, b, _ = aggregate
    pairs = [frontiers(x[i], a.max() - a[i], b.max(), scale) for i in np.flatnonzero(matched)]
    points = (1, 2, 5, 10, 20)
    print("cap(pp) | " + " | ".join(STATES))
    for d in points:
        counts = np.bincount([state(a, b, d * scale // 100) for a, b in pairs], minlength=len(STATES))
        print(d, *counts, sep=" | ")
    for p in (20, 100):
        rev, finite = np.sum([classify(a, b, p * scale // 100) for a, b in pairs], axis=0)
        print(f"0–{p} pp: {rev} extended-order reversals; {finite} within jointly feasible breadth; "
              f"{rev - finite} require a one-sided-reachability witness")
    sampled_rev = sum(bool({1, 3} & s and {2, 4} & s) for a, b in pairs
                      for s in [{state(a, b, d * scale // 100) for d in points}])
    print(f"Grid at {points} pp detects {sampled_rev} extended-order reversals.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("helm", type=Path)
    p.add_argument("open_llm", type=Path)
    p.add_argument("--digits", type=int, default=9, choices=range(2, 13))
    args = p.parse_args()
    scale = 10 ** args.digits
    rows = json.loads(args.helm.read_text())["rows"]
    board_check("HELM MMLU", np.array([[c["value"] for c in row[2:]] for row in rows]), scale)
    board_check("Open LLM", pd.read_parquet(args.open_llm)[TASKS].to_numpy() / 100, scale)


if __name__ == "__main__":
    main()
