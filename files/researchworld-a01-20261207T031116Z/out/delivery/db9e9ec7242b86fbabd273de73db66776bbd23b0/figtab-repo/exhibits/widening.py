#!/usr/bin/env python3
"""Reconcile and display the post-results OLL 20-pp widening diagnostic separately."""

import argparse
from collections import Counter
import json
from pathlib import Path

import pyarrow.parquet as pq

from primary import digest, records, require, same
from render import stack, tabular


STATES = ("neither", "median_only", "mean_only", "both")
NAMES = ("Neither", "Median only", "Mean only", "Both")
PATTERNS = ("gain_preserves", "gap_suffices", "both_crossed_win", "both_crossed_lose")


def evaluate(a, b):  # boolean mean reach, then median reach
    return STATES[int(b) + 2 * int(a)]


def render(analysis, assets, receipt):
    secondary = analysis / "secondary"
    parent = analysis / "results/primary/ollv2"
    manifest = json.loads((secondary / "manifest.json").read_text())
    files = {"oll_20pp_summary.json", "oll_20pp_crossed_cases.parquet"}
    same(set(manifest["files"]), files, "secondary widening file set")
    for key, val in manifest["files"].items():
        same(digest(secondary / key), val, (key, "SHA-256"))
    s = json.loads((secondary / "oll_20pp_summary.json").read_text())
    same(s["primary_manifest_sha256"], digest(parent / "manifest.json"), "primary OLL join")
    same((s["board"], s["endpoint"], s["dose"], s["d"], s["state_order"], s["same_ids_both_breadths"]),
         ("ollv2", "sole_first", 20, 6, list(STATES), True), "widening design")
    native = json.loads((parent / "manifest.json").read_text())
    for fname in ("cases.parquet", "targets.parquet"):
        same(native["files"][fname], digest(parent / fname), (fname, "SHA-256"))
    ids = {r["target"] for r in pq.read_table(parent / "targets.parquet", columns=["target", "cardinal_pair"]).to_pylist()
           if r["cardinal_pair"]}
    original = {(r["target"], r["rule"]): r["k"] for r in pq.read_table(parent / "cases.parquet",
                filters=[("dose", "=", 20)], columns=["target", "rule", "k"]).to_pylist()}
    rows = records(pq.read_table(secondary / "oll_20pp_crossed_cases.parquet").to_pylist(), ("target",),
                   [(i,) for i in ids], "secondary widening cells")
    same((len(ids), 4 * len(ids), 0), (s["n"], s["diagonal_decisions_checked"], s["diagonal_disagreements"]), "widening support")
    transitions, crosses = Counter(), Counter()
    for (i,), r in rows.items():
        wins = {}
        for k in (3, 6):
            a, b = (r[f"{rule}_gain_k{k}"] > r[f"{rule}_gap"] for rule in ("mean", "median"))
            expect = tuple(original[i, rule] is not None and original[i, rule] <= k for rule in ("mean", "median"))
            same((a, b, evaluate(a, b)), (*expect, r[f"state_k{k}"]), (i, k, "original and replay state"))
            wins[k] = (a, b)
        require(all(before <= after for before, after in zip(wins[3], wins[6])), (i, "budget monotonicity"))
        transitions[r["state_k3"], r["state_k6"]] += 1
        wa, wb = wins[6]
        ca, cb = r["mean_gain_k6"] > r["median_gap"], r["median_gain_k6"] > r["mean_gap"]
        same((ca, cb), (r["mean_wins_median_gap_k6"], r["median_wins_mean_gap_k6"]), (i, "cross-gain booleans"))
        pat = (None if wa == wb else "both_crossed_win" if ca and cb else "both_crossed_lose" if not (ca or cb)
               else "gain_preserves" if ca == wa else "gap_suffices")
        same(pat, r["crossed_class_k6"], (i, "wider crossed class"))
        if pat:
            crosses[r["state_k6"], pat] += 1
    matrix = [[transitions[i, j] for j in STATES] for i in STATES]
    same(matrix, s["k3_row_by_k6_column"], "widening transition matrix")
    counts = [[crosses[state, p] for p in PATTERNS] for state in STATES[1:3]]
    same(dict(zip(STATES[1:3], [dict(zip(PATTERNS, a)) for a in counts])), s["k6_crossed_counts"], "widened crossed gaps")
    snap = "widening-manifest-sha256:" + digest(secondary / "manifest.json")
    assets.mkdir(parents=True, exist_ok=True)
    a, b = (assets / f"widening_{name}.tex" for name in ("transition", "crossed"))
    tabular(a, "lrrrrr", ("At $k=3$", *NAMES, "Total"),
            [[k, *[f"{x:,}" for x in v], f"{sum(v):,}"] for k, v in zip(NAMES, matrix)], snap)
    tabular(b, "lrrrr", ("At $k=6$", stack("Gain", "separates"), stack("Gap", "separates"), stack("Both", "pass"), stack("Both", "fail")),
            [[k, *v] for k, v in zip(NAMES[1:3], counts)], snap)
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(dict(snapshot=snap, assets_sha256={f.name: digest(f) for f in (a,b)}), indent=2) + "\n")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis", type=Path)
    p.add_argument("assets", type=Path)
    p.add_argument("receipt", type=Path)
    a = p.parse_args()
    render(a.analysis, a.assets, a.receipt)


if __name__ == "__main__":
    main()
