#!/usr/bin/env python3
"""Write a tabular-only TeX insert and an exact keyed cell map; no aggregation."""

import argparse
from itertools import groupby
import json
import math
from pathlib import Path


STATUS = {
    "undefined": "NA",
    "no_support": "No support",
    "missing": "Missing",
    "failed": "Failed",
    "not_run": "Not run",
    "not_applicable": "n/a",
    "timeout": "Timed out",
}
ESCAPE = {
    "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "\\": r"\textbackslash{}",
}
DIRECTION = {"lower": r" $\downarrow$", "higher": r" $\uparrow$", "none": ""}
BREAK = r" \\" + "\n"


def need(ok, message):
    if not ok:
        raise ValueError(message)


def tex_text(text):
    return "".join(ESCAPE.get(c, c) for c in text)


def strut_text(text, alignment="l"):
    lines = text.splitlines()
    if len(lines) < 2:
        return "{" + tex_text(text) + "}"
    return r"\shortstack[" + alignment + "]{" + BREAK.join(r"\strut " + tex_text(t) for t in lines) + "}"


def finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def fmt(value, digits, signed=False):
    rounded = f"{value:.{digits}f}"
    if rounded.startswith("-") and float(rounded) == 0:
        return rounded[1:]
    return "+" + rounded if signed and float(rounded) > 0 else rounded


def numeric(cell, column):
    values = [cell.get(k) for k in ("estimate", "lower", "upper")]
    status = cell["status"]
    if status != "measured":
        need(status in STATUS and values == [None, None, None], "invalid or numeric unavailable cell")
        need(isinstance(cell.get("reason"), str) and cell["reason"].strip(), "unavailable cell needs a reason")
        return r"\textit{" + STATUS[status] + "}"
    estimate, lower, upper = values
    need(finite(estimate), "measured cell needs a finite estimate")
    if cell.get("checked_zero_identity"):
        need(values == [0, 0, 0], "zero identity contradicts the frozen estimate or bounds")
        return "$0$ (identity)"
    digits = column["digits"]
    value = fmt(estimate, digits, column.get("signed", False))
    if column["format"] == "estimate_ci":
        need(finite(lower) and finite(upper) and lower <= upper, "invalid interval")
        value += r"\;[" + fmt(lower, digits) + r",\," + fmt(upper, digits) + "]"
    else:
        need(lower is None and upper is None, "unmapped interval; declare an interval column or omit endpoints")
    return "$" + value + "$"


def index(spec):
    snapshot = spec.get("snapshot")
    need(isinstance(snapshot, str) and snapshot.strip(), "missing snapshot")
    rows, columns = (spec[k] for k in ("rows", "columns"))
    for what, block in (("row", rows), ("column", columns)):
        ids = [item["id"] for item in block]
        need(all(isinstance(k, str) and k.strip() for k in ids), f"blank {what} id")
        need(ids and len(ids) == len(set(ids)), f"empty or duplicate {what} ids")
    cols = {c["id"]: c for c in columns}
    groups = [g for g, _ in groupby(c["group"] for c in columns)]
    need(len(groups) == len(set(groups)), "table group columns must be contiguous")
    for c in columns:
        need(c["direction"] in DIRECTION, f"{c['id']}: invalid metric direction")
        need(type(c["digits"]) is int and 0 <= c["digits"] <= 8, f"{c['id']}: invalid precision")
        need(c["format"] in {"estimate", "estimate_ci"}, f"{c['id']}: invalid numeric format")
        need(bool(c["unit"].strip()), f"{c['id']}: declare unit (use 'unitless' if applicable)")
    needed = {(r["id"], c["id"]) for r in rows for c in columns}
    cells = {}
    for cell in spec["cells"]:
        key = (cell["row"], cell["column"])
        need(key in needed and key not in cells, f"off-grid or duplicate cell {key}")
        need(cell.get("snapshot") == snapshot, f"{key}: stale snapshot")
        need(isinstance(cell.get("source_key"), str) and cell["source_key"].strip(), f"{key}: missing source key")
        need(cell["unit"] == cols[key[1]]["unit"], f"{key}: unit mismatch")
        cells[key] = cell
    need(needed == cells.keys(), f"unfilled planned cells: {sorted(needed - cells.keys())}")
    return cells


def render(spec):
    cells = index(spec)
    columns = spec["columns"]
    tex = [r"\begin{tabular}{@{}l" + "r" * len(columns) + r"@{}}" + "\n", "\\toprule\n"]
    spans = []
    headings = [""]
    start = 2
    for group, members in groupby(columns, key=lambda c: c["group"]):
        n = len(list(members))
        headings.append(r"\multicolumn{" + str(n) + "}{c}{" + tex_text(group) + "}")
        if group:
            spans.append(r"\cmidrule(lr){" + f"{start}-{start + n - 1}" + "}")
        start += n
    if spans:
        tex.extend((" & ".join(headings) + BREAK, " ".join(spans) + "\n"))
    tex.append(" & ".join([strut_text(spec["stub"])] + [
        r"\multicolumn{1}{c}{" + strut_text(c["label"], "c") + DIRECTION[c["direction"]] + "}"
        for c in columns]) + BREAK)
    tex.append("\\midrule\n")
    ledger = []
    for row in spec["rows"]:
        if row.get("separator_before"):
            tex.append("\\addlinespace\n")
        line = [strut_text(row["label"])]
        for col in columns:
            cell = cells[row["id"], col["id"]]
            mark = numeric(cell, col)
            line.append(mark)
            ledger.append({**cell, "row_label": row["label"], "header_path": [col["group"], col["label"]],
                           "direction": col["direction"], "rendered_tex": mark})
        tex.append(" & ".join(line) + BREAK)
    tex.extend(("\\bottomrule\n", "\\end{tabular}\n"))
    return "".join(tex), {"snapshot": spec["snapshot"], "cells": ledger}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("out", type=Path, help="path of the tabular-only .tex insert")
    args = parser.parse_args()
    spec = json.loads(args.bundle.read_text(encoding="utf-8"))
    tex, ledger = render(spec)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(tex, encoding="utf-8")
    args.out.with_name(args.out.stem + "-cells.json").write_text(
        json.dumps(ledger, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
