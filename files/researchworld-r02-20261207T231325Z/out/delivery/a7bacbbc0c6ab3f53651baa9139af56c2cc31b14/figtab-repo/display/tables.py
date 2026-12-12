#!/usr/bin/env python3
"""Format main result tables from keyed production records, without estimating effects."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

METHODS = {"HX-P": "P", "HX-F": "F20", "HX-S": "S"}
CHOICE = {
    "D10-P03-N1599-FAR": ("Dominant excluded (FAR)", ("HX-F",)),
    "D10-P03-N1599-OVERLAP": ("Matched score laws (OVERLAP)", ("HX-F", "HX-P")),
}
CHOICE_METRICS = ("C_I", "C_B", "V_I", "V_B")
REAL_GROUPS = ("all", "k1", "k2-3", "k4+")
REAL_METRICS = (*REAL_GROUPS, "V_I", "V_B")
FLOOR = {"eligible": "Eligible", "fails": "Below floor", "uncertain": "Uncertain",
         "descriptive": "Descriptive"}
DECISION = {
    "floor_fails": "Coverage floor not met",
    "floor_favors_s": "Coverage floor favors S",
    "floor_favors_peer": "Coverage floor favors {peer}",
    "floor_uncertain": "Coverage floor uncertain",
    "match_unresolved": "Comparable coverage not established",
    "s_smaller": "Comparable coverage; S preferred",
    "peer_smaller": "Comparable coverage; {peer} preferred",
    "size_equivalent": "Comparable coverage; no material size difference",
    "size_tradeoff": "Comparable coverage; reference-dependent size",
    "size_unresolved": "Comparable coverage; size decision unresolved",
}
STATUS = {"observed", "undefined", "failed", "not_attempted", "ineligible", "censored"}
FIELDS = ("table", "row", "column", "unit", "status", "value", "used", "planned", "locator", "note")
END = " \\\\"


def indexed(rows, fields, expected):
    result = {}
    for row in rows:
        key = tuple(row[f] for f in fields)
        if key in result or key not in expected:
            raise ValueError(f"Duplicate or unexpected key {key!r}")
        result[key] = row
    if result.keys() != expected:
        raise ValueError(f"Missing keys {sorted(expected - result.keys())}")
    return result


def count(n):
    return type(n) is int and n >= 0


class Cells:
    """Audit numeric tokens directly from the call site emitting each visible cell."""
    def __init__(self, table):
        self.table = table
        self.observed = {0: [], 2: []}
        self.canonical = {0: [], 2: []}
        self.keys = set()

    def put(self, row, col, source, kind):
        key = (row, col)
        if key in self.keys:
            raise ValueError(f"Cell emitted twice: {key!r}")
        self.keys.add(key)
        v = source["value"]
        note = source.get("note", "")
        locator = source.get("locator", "")
        used, planned, status = (source[k] for k in ("used", "planned", "status"))
        if (not count(used) or not count(planned) or used > planned or status not in STATUS
                or not isinstance(locator, str) or not locator.strip()):
            raise ValueError(f"Invalid support or locator: {key!r}")
        if (used < planned or status != "observed") and not note.strip():
            raise ValueError(f"Missing support requires a note: {key!r}")
        digits = 0 if kind == "count" else 2
        unit = {"count": source.get("count_unit", "images"), "delta": "percentage points"}.get(kind, "percent")
        number = ""
        unrounded = ""
        if status != "observed":
            if v is not None:
                raise ValueError(f"Undefined or failed cell has a value: {key!r}")
            token = "---"
        elif kind == "count":
            if not count(v):
                raise ValueError(f"Invalid count: {key!r}")
            token = number = str(v)
            unrounded = v
        else:
            if not (type(v) in (int, float) and math.isfinite(v) and used > 0
                    and (kind != "rate" or 0 <= v <= 1)):
                raise ValueError(f"Invalid numeric cell: {key!r}")
            unrounded = 100 * v
            number = f"{unrounded:.2f}"
            if float(number) == 0:
                number = "0.00"
            token = number if v == 0 or number != "0.00" else (r"$<0.01$" if v > 0 else r"$>-0.01$")
        record = dict(zip(FIELDS, (self.table, row, col, unit, status, number, used, planned, locator, note)))
        self.observed[digits].append(record)
        self.canonical[digits].append(dict(record, value=unrounded))
        return token

    def write(self, out):
        for digits, rows in self.observed.items():
            if rows:
                with (out / f"{self.table}-cells-{digits}.csv").open("w", encoding="utf-8", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=FIELDS)
                    writer.writeheader()
                    writer.writerows(rows)


def render_choice(doc):
    cells = Cells("choice-summary")
    levels = indexed(doc["levels"], ("cell", "method", "metric"),
                     {(c, m, k) for c in CHOICE for m in METHODS for k in CHOICE_METRICS})
    floors = indexed(doc["floors"], ("cell", "method"), {(c, m) for c in CHOICE for m in METHODS})
    decisions = indexed(doc["decisions"], ("cell", "peer"),
                        {(c, m) for c, (_, peers) in CHOICE.items() for m in peers})
    if any(not row.get("locator") for row in [*floors.values(), *decisions.values()]):
        raise ValueError("Decision/floor without upstream locator")
    lines = [r"\begin{tabular}{@{}lrrrrl@{}}", r"\toprule",
             r"& \multicolumn{2}{c}{Coverage (\%)} & \multicolumn{2}{c}{Size (\%)} &" + END,
             r"\cmidrule(lr){2-3}\cmidrule(lr){4-5}",
             r"Method & Interior & Boundary & Interior & Boundary & Coverage floor" + END,
             r"\midrule"]
    for c, (title, peers) in CHOICE.items():
        lines.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\textit{{{title}}}}}" + END)
        for m, label in METHODS.items():
            state = floors[c, m]["state"]
            if (state == "descriptive") != (c == next(iter(CHOICE)) and m == "HX-P"):
                raise ValueError(f"Incorrectly assigned descriptive status: {c}/{m}")
            vals = [cells.put(f"{c}/{m}", k, levels[c, m, k], "rate") for k in CHOICE_METRICS]
            lines.append(" & ".join((label, *vals, FLOOR[state])) + END)
        for peer in peers:
            result = DECISION[decisions[c, peer]["state"]].format(peer=METHODS[peer])
            # Contrast verdict is analysis-owned; enforce the basic eligibility prerequisite.
            uses_size = decisions[c, peer]["state"].startswith(("size_", "s_smaller", "peer_smaller"))
            if uses_size and any(floors[c, m]["state"] != "eligible" for m in ("HX-S", peer)):
                raise ValueError(f"Size verdict despite unconfirmed coverage floors: {c}/{peer}")
            lines.append(rf"\multicolumn{{6}}{{@{{}}l}}{{S vs. {METHODS[peer]}: {result}}}" + END)
        if c != next(reversed(CHOICE)):
            lines.append(r"\midrule")
    lines += [r"\bottomrule", r"\end{tabular}"]
    return lines, cells


def render_real(doc):
    cells = Cells("cifar10h")
    sizes = doc["calibration_sizes"]
    if (len(sizes) != 4 or any(not count(n) or n < 1 for n in sizes) or sizes != sorted(set(sizes))):
        raise ValueError("Expected four distinct, increasing calibration sizes")
    levels = indexed(doc["levels"], ("n", "method", "metric"),
                     {(n, m, k) for n in sizes for m in METHODS for k in REAL_METRICS})
    test_n = indexed(doc["test_counts"], ("group",), {(g,) for g in REAL_GROUPS})
    cal_n = indexed(doc["calibration_counts"], ("n", "group"),
                    {(n, g) for n in sizes for g in REAL_GROUPS[1:]})
    if test_n["all",]["value"] != sum(test_n[g,]["value"] for g in REAL_GROUPS[1:]):
        raise ValueError("Test groups do not partition the held-out cohort")
    for g in REAL_GROUPS[1:]:
        values = [cal_n[n, g]["value"] for n in sizes]
        if values != sorted(values):
            raise ValueError(f"Nested calibration group count decreases: {g}")
    header_labels = ("All", "$k=1$", "$2$--$3$", "$k\\geq4$")
    heads = [r"\shortstack{" + label + r"\\(" + cells.put("test", k, test_n[k,], "count") + ")}"
             for k, label in zip(REAL_GROUPS, header_labels)]
    lines = [r"\begin{tabular}{@{}lrrrrrr@{}}", r"\toprule",
             r"& \multicolumn{4}{c}{Vote-histogram coverage (\%)} & \multicolumn{2}{c}{Size (\%)}" + END,
             r"\cmidrule(lr){2-5}\cmidrule(lr){6-7}",
             "Method & " + " & ".join(heads) + r" & $V_{\mathrm I}$ & $V_{\mathrm B}$" + END,
             r"\midrule"]
    totals = indexed(doc["calibration_totals"], ("n",), {(s,) for s in sizes})
    for n in sizes:
        if sum(cal_n[n, g]["value"] for g in REAL_GROUPS[1:]) != n:
            raise ValueError(f"Calibration groups do not sum to n={n}")
        counts = [cells.put(f"cal/{n}", g, cal_n[n, g], "count") for g in REAL_GROUPS[1:]]
        # Printed calibration total has an independent source cell, just like group counts.
        total = totals[n,]
        if total["value"] != n:
            raise ValueError(f"Calibration total differs from defined slice n={n}")
        n_str = cells.put(f"cal/{n}", "all", total, "count")
        lines.append(rf"\multicolumn{{7}}{{@{{}}l}}{{\textit{{Calibration $n={n_str}$: "
                     + ", ".join(counts) + r" per support group}}" + END)
        for m, label in METHODS.items():
            for g in REAL_GROUPS:
                if levels[n, m, g]["planned"] != test_n[g,]["value"]:
                    raise ValueError(f"Coverage denominator disagrees with group count: {n}/{m}/{g}")
            vals = [cells.put(f"{n}/{m}", k, levels[n, m, k], "rate") for k in REAL_METRICS]
            lines.append(" & ".join((label, *vals)) + END)
        if n != sizes[-1]:
            lines.append(r"\addlinespace[2pt]")
    lines += [r"\bottomrule", r"\end{tabular}"]
    return lines, cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("table", choices=["choice-summary", "cifar10h"])
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--fixture", action="store_true", help="enable and mark a local formatter sentinel")
    args = parser.parse_args()
    raw = args.input.read_bytes()
    doc = json.loads(raw)
    src = doc["source"]
    if not src.get("revision") or not src.get("locator"):
        raise ValueError("Missing result revision or locator")
    if src["stage"] != "production" and not (args.fixture and src["stage"] == "fixture"):
        raise ValueError("Only production results are eligible (use --fixture for a unit test)")
    lines, cells = (render_choice if args.table == "choice-summary" else render_real)(doc)
    args.output.mkdir(parents=True, exist_ok=True)
    if args.fixture:
        ncols = 6 if args.table == "choice-summary" else 7
        lines.insert(2, rf"\multicolumn{{{ncols}}}{{c}}{{\textbf{{TEST FIXTURE}}}}" + END)
    tex = "\n".join(lines) + "\n"
    (args.output / f"{args.table}.tex").write_text(tex, encoding="utf-8")
    cells.write(args.output)
    meta = {"source": src, "input_sha256": hashlib.sha256(raw).hexdigest(),
            "fixture": args.fixture, "method_labels": METHODS}
    if args.table == "choice-summary":
        meta.update(floors=doc["floors"], decisions=doc["decisions"])
    (args.output / f"{args.table}-metadata.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
