"""Checked adapter to the released analysis packet (see analysis/SCHEMA.md)."""

from __future__ import annotations

import gzip
import json
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from orderings import Directions
from reachability import RULES, BoardRow, Budget, Case, Panel
from reversal_panels import ComparisonDomains

BOARDS = {"helm": "HELM MMLU", "open": "Open LLM Leaderboard"}
MAIN_CAPS = (2, 5, 10)
GRID_CAPS = (1, 2, 5, 10, 20)
PAIR_KEYS = {"left_only_reachable": "a_only", "left_fewer_tasks": "a_fewer_both_finite",
             "equal_finite": "finite_tie", "right_fewer_tasks": "b_fewer_both_finite",
             "right_only_reachable": "b_only", "both_impossible": "joint_impossible",
             "unresolved": "unresolved"}


def solver_budget(record: dict) -> Budget:
    status = record["status"]
    if status == "optimal":
        return Budget("finite", record["k"])
    if status == "impossible":
        return Budget("impossible", record["k"])
    if status == "unresolved" and record["k"] is None:
        return Budget("unresolved", lb=record.get("lower"), ub=record.get("upper"))
    raise ValueError(f"unrecognized solver status/record {record!r}")


class Results:
    def __init__(self, root: Path):
        self.root = root
        self.read: set[Path] = set()

    def json(self, path: str) -> dict:
        source = self.root / path
        self.read.add(source)
        return json.loads(source.read_text())

    def jsonl(self, path: str):
        source = self.root / path
        self.read.add(source)
        with gzip.open(source, "rt", encoding="utf-8") as stream:
            for line in stream:
                yield json.loads(line)


class Board:
    def __init__(self, results: Results, key: str):
        self.key, self.label = key, BOARDS[key]
        stem = f"{key}-primary/{key}-"
        self.doc = results.json(stem + "board.json")
        self.summary = results.json(stem + "primary-summary.json")
        self.reversal_summary = results.json(stem + "reversal-summary.json")
        self.m = self.doc["tasks"]
        self.ids = [r["id"] for r in self.doc["entrant_rows"]]
        self.groups = {**self.doc["groups"], "native_challengers": sorted(
            self.doc["groups"]["mean_rank_2_5"] + self.doc["groups"]["mean_rank_6_20"])}
        if (self.doc["board"] != key or len(self.doc["task_ids"]) != self.m
                or len(set(self.ids)) != len(self.ids) or len(self.ids) != self.doc["entrants"]
                or self.groups["matched"] != self.doc["matched"]):
            raise ValueError(f"inconsistent board index for {key}")
        self.records: dict[int, dict[int, dict]] = defaultdict(dict)
        for record in results.jsonl(stem + "primary-cases.jsonl.gz"):
            cap, target = record["cap"], record["target"]
            if (record["board"] != key or record["scenario"] != "display_additive"
                    or not 0 <= target < len(self.ids) or target in self.records[cap]
                    or set(record["rules"]) != set(RULES)):
                raise ValueError(f"invalid primary record for {key}/{cap}/{target}")
            self.records[cap][target] = record["rules"]
        if set(self.records) != {0, *GRID_CAPS, 30, 50, 100} or any(
                len(records) != len(self.ids) for records in self.records.values()):
            raise ValueError(f"absent primary cap or target for {key}")
        self.frontiers = {}
        for item in results.jsonl(stem + "frontiers.jsonl.gz"):
            p = item["target"]
            if p in self.frontiers:
                raise ValueError(f"duplicate frontier {key}/{p}")
            self.frontiers[p] = item
        if set(self.frontiers) != set(self.doc["matched"]):
            raise ValueError(f"wrong frontier cohort for {key}")

    def panel(self, cap: int, group: str = "matched") -> Panel:
        indices = self.groups[group]
        ids = [self.ids[i] for i in indices]
        panel = Panel(self.m, ids, (Case(self.ids[i], rule, solver_budget(record))
                                    for i in indices for rule, record
                                    in self.records[cap][i].items()))
        # Cross-check against the analysis summary wherever it has this cohort.
        general = self.summary["groups"].get(group, {}).get(str(cap))
        if general:
            if general["n_targets"] != panel.n:
                raise ValueError(f"summary denominator mismatch for {self.key}/{group}/{cap}")
            for r in RULES:
                curve = panel.curve(r)
                if curve.unresolved == 0 and tuple(general["reach_count"][r]) != curve.reach:
                    raise ValueError(f"summary curve mismatch for {self.key}/{group}/{cap}/{r}")
            for (l, r), counts in panel.paired_counts().items():
                source = general["pairs"][f"{l}__{r}"]
                if any(source.get(PAIR_KEYS[k], 0) != v for k, v in counts.items()):
                    raise ValueError(f"summary pair mismatch for {self.key}/{group}/{cap}/{l}/{r}")
        return panel

    def row(self, caps, group="matched") -> BoardRow:
        return BoardRow(self.label, [self.panel(cap, group) for cap in caps])

    def comparison(self) -> ComparisonDomains:
        indices = self.doc["matched"]
        def directions(p, domain):
            w = self.frontiers[p][domain]
            return Directions(self.ids[p], "mean_fewer" in w, "median_fewer" in w,
                              "mean_only" in w, "median_only" in w)
        domains = ComparisonDomains(self.label, [self.ids[i] for i in indices],
                                    [directions(i, "main") for i in indices],
                                    [directions(i, "full") for i in indices])
        for d, counts in zip(("main", "full"), domains.summaries(), strict=True):
            source = self.reversal_summary[d]
            if (self.reversal_summary["n_targets"] != len(indices)
                    or source.get("both_finite_reversal", 0) != counts["reversal_finite"]
                    or source.get("reversal", 0) != (counts["reversal_finite"]
                                                      + counts["reversal_needs_unreachability"])):
                raise ValueError(f"reversal decomposition disagrees with {self.key}/{d} analysis")
        return domains

    def cap_at(self, value_pair) -> Fraction:
        """Convert an exact rational analysis cap to displayed points."""
        return Fraction(*value_pair) * 100 / self.doc["lattice"]
