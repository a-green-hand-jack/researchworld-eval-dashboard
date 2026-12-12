#!/usr/bin/env python3
"""Compact whole-roster contrast, without using baseline ranks or a selected cohort."""

import argparse
from collections import Counter
import json
from pathlib import Path

from evidence import PAIR_FIELDS, RULES, Board, pair_outcome
from read_audit import BOARD_INFO, CAP_POINTS, K_FIELDS, decode_case, int_num, read_csv

CAP = 20  # primary grid, selected for the full-roster contrast in the Outline


def counts_at(source, key, metadata, cap):
    title, unit, *_ = BOARD_INFO[key]
    ids = tuple(r["id"] for r in read_csv(source / f"{key}_entrants.csv"))
    board = Board(key, title, metadata["m"], unit, ids)
    n = len(ids)
    if n != metadata["n"]:
        raise ValueError(f"{key}: roster size disagrees with metadata")
    cases = {}
    for row in read_csv(source / f"{key}_cases.csv"):
        if int_num(row["cap_lattice"]) != cap * CAP_POINTS:
            continue
        i = int_num(row["index"])
        if not 0 <= i < n or ids[i] != row["id"]:
            raise ValueError(f"{key}: incorrect index-to-ID join at cap {cap}: {row}")
        case = decode_case(row, board)
        ck = (i, case.rule)
        if ck in cases or case.status == "unresolved":
            raise ValueError(f"{key}: duplicate or unresolved full-roster case at cap {cap}: {row}")
        cases[ck] = case
    if len(cases) != n * len(RULES):
        raise ValueError(f"{key}: full-roster case coverage fails at cap {cap}")
    reach = {r: sum(cases[i, r].status == "optimal" for i in range(n)) for r in RULES}
    pair = Counter(pair_outcome(cases[i, "mean"], cases[i, "median"]) for i in range(n))
    aggregate = [r for r in read_csv(source / f"{key}_paired.csv")
                 if r["group"] == "all" and r["rule_a"] == "mean" and r["rule_b"] == "median"
                 and int_num(r["cap_lattice"]) == cap * CAP_POINTS]
    if len(aggregate) != 1 or int_num(aggregate[0]["n"]) != n or any(
            int_num(aggregate[0][col]) != pair[k] for k, col in zip(PAIR_FIELDS, K_FIELDS, strict=True)):
        raise ValueError(f"{key}: full-roster paired counts disagree with per-case inputs")
    return dict(n=n, reach=reach, pair=pair)


def tabular(metadata, source):
    helm, openllm = (counts_at(source, k, metadata[k], CAP) for k in BOARD_INFO)
    out = [r"\begin{tabular}{@{}lrr@{}}", r"\toprule",
           r"Outcome & HELM MMLU & Open LLM Leaderboard \\", r"\midrule"]

    def row(name, a, b):
        out.append(f"{name} & {a:,d} & {b:,d}" + r" \\")

    row("Full roster", helm["n"], openllm["n"])
    for r in RULES:
        row(f"Reachable under {'Borda' if r == 'borda' else r}", helm["reach"][r], openllm["reach"][r])
    out.append(r"\midrule")
    out.append(r"\multicolumn{3}{@{}l}{\textit{Mean vs. median, paired within entrant}} \\")
    for key, name in (("a_fewer", "Both reachable: mean fewer tasks"), ("tie", "Both reachable: equal tasks"),
                      ("b_fewer", "Both reachable: median fewer tasks"), ("a_only", "Mean only reachable"),
                      ("b_only", "Median only reachable"), ("neither", "Neither reachable")):
        row(name, helm["pair"][key], openllm["pair"][key])
    return "\n".join(out + [r"\bottomrule", r"\end{tabular}", ""])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis_results", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    source = args.analysis_results
    metadata = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
    args.output.write_text(tabular(metadata, source), encoding="utf-8")


if __name__ == "__main__":
    main()
