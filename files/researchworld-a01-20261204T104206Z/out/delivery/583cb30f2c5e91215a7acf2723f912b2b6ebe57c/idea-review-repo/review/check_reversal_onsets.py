"""Review-only check: python review/check_reversal_onsets.py analysis/results

Reads the delivered per-entrant cap partitions, not the inverse summary counters.
Computes the smallest upper end of a cap window [0,H] witnessing both directions.
"""

from collections import Counter
from pathlib import Path
import gzip
import json
import sys


def first_reversals(steps, full):
    first = {"extended": [None, None], "finite": [None, None]}
    cursor = 0
    for step in steps:
        lo, hi = step["lo"], step["hi"]
        assert lo == cursor and hi >= lo
        cursor = hi + 1
        a, b = step["k_mean"], step["k_median"]
        for direction, (winner, other) in enumerate(((a, b), (b, a))):
            if winner is None or (other is not None and winner >= other):
                continue
            if first["extended"][direction] is None:
                first["extended"][direction] = lo
            if other is not None and first["finite"][direction] is None:
                first["finite"][direction] = lo
    assert cursor == full + 1
    return first


def check(root):
    for board in ("helm", "open_llm"):
        path = root / board
        audit = json.loads((path / "audit.json").read_bytes())
        tick = audit["ticks_per_unit"]
        points = audit["cap_ticks_per_point"]
        onsets = {"extended": [], "finite": []}
        counts = Counter()
        with gzip.open(path / "inverse.jsonl.gz", "rt", encoding="utf-8") as f:
            for rec in map(json.loads, f):
                counts["targets"] += 1
                first = first_reversals(rec["steps"], tick)
                if board == "helm" and None not in first["finite"]:
                    # Once odd median is reachable its budget is constant; mean can catch it,
                    # but the mean cannot get worse than median as the cap increases further.
                    assert first["finite"][1] < first["finite"][0]
                earliest = {k: max(vals) if None not in vals else None for k, vals in first.items()}
                for name, onset in earliest.items():
                    if onset is not None:
                        onsets[name].append(onset / points)
                    for bound in (20, 100):
                        present = onset is not None and onset <= bound * points
                        flags = rec["domains"][f"0_{bound}"]
                        assert present == flags["reversal" if name == "extended" else "both_finite_reversal"]
                        counts[bound, name] += present
        assert counts["targets"] == audit["matched_count"]
        print(board, "targets", counts["targets"])
        for (name, obs), field in zip(onsets.items(), ("reversal", "both_finite_reversal")):
            for bound in (20, 100):
                assert counts[bound, name] == audit["inverse_counts"][f"0_{bound}"][field]
            high = [x for x in obs if x > 20]
            print(name, "reversals through 20/50/100 points:", *(sum(x <= t for x in obs) for t in (20, 50, 100)))
            if high:
                print(name, "first cap above 20 points:", f"{min(high):.6f}–{max(high):.6f}")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
