#!/usr/bin/env python3
"""Generate booktabs fragments from validated scorer projections (no estimation)."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

ESCAPES = dict(zip(r"\&%$#_{}~^", (r"\textbackslash{}", r"\&", r"\%", r"\$", r"\#", r"\_",
                                   r"\{", r"\}", r"\textasciitilde{}", r"\textasciicircum{}")))
DASH = r"\textemdash{}"


def text(value):
    if not isinstance(value, str) or not value.strip() or any(c in "\r\n" for c in value):
        raise ValueError(f"expected one nonempty literal text line, got {value!r}")
    return "".join(ESCAPES.get(c, c) for c in value)


def integer(value):
    if type(value) is not int or value < 0:
        raise ValueError(f"expected nonnegative integer, got {value!r}")
    return str(value)


def finite(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError(f"expected finite numeric statistic, got {value!r}")
    return value


def num(value, digits, signed=False):
    finite(value)
    rendered = f"{value:.{digits}f}"
    if float(rendered) == 0:
        return f"{0:.{digits}f}"  # No misleading negative zero after rounding.
    return "+" + rendered if signed and value > 0 else rendered


def estimate(value, digits, signed=False):
    if value is None:
        return DASH
    midpoint = num(value["estimate"], digits, signed)
    if value["interval"] is None:
        return f"${midpoint}$"
    low, high = value["interval"]
    if finite(low) > finite(high):
        raise ValueError(f"interval limits reversed: [{low}, {high}]")
    return rf"${midpoint}\;[{num(low, digits)},\,{num(high, digits)}]$"


def fragment(alignment, headings, row_blocks):
    lines = [r"\begingroup", r"\small", r"\setlength{\tabcolsep}{4pt}",
             r"\begin{tabular}{@{}" + alignment + r"@{}}", r"\toprule",
             " & ".join(headings) + r" \\", r"\midrule"]
    for i, (title, rows) in enumerate(row_blocks):
        if not rows:
            raise ValueError("empty table block")
        if title:
            if i:
                lines.append(r"\addlinespace[2pt]")
            lines += [r"\multicolumn{" + str(len(headings)) + r"}{@{}l}{\textit{" + text(title) + r"}} \\"]
        for row in rows:
            if len(row) != len(headings):
                raise ValueError("table row does not match number of columns")
            lines.append(" & ".join(row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
    return "\n".join(lines) + "\n"


def controlled(payload):
    """Absolute family summaries and paired differences, clearly separate blocks."""
    digits = payload.get("digits", 2)
    if type(digits) is not int or not 1 <= digits <= 4:
        raise ValueError("digits: expected 1–4; use unrounded values for decisions")
    blocks = []
    for key, title, signed in [("policies", "Absolute error", False), ("contrasts", "Paired MAE gains", True)]:
        rows = []
        for r in payload[key]:
            d = r.get("digits", digits)
            if type(d) is not int or not 1 <= d <= 4:
                raise ValueError("row digits: expected 1–4; use unrounded values for decisions")
            rows.append([text(r["label"]), estimate(r["macro"], d, signed), estimate(r["tail"], d, signed),
                         integer(r["families"])])
        blocks.append((title, rows))
    return fragment("lrrr", ["Policy or contrast", "Macro MAE", "Tail MAE", "Families"], blocks)


def support(payload):
    """An operational budget table: recorded outcomes and same-target baseline."""
    rows = []
    budgets = [r["k"] for r in payload["budgets"]]
    if not budgets or budgets[0] != 0 or budgets != sorted(set(budgets)):
        raise ValueError("attempted budgets must be unique and increasing, starting at k=0")
    extras = payload.get("extended", False)
    for r in payload["budgets"]:
        returned = r["mean_returned"]
        if returned is not None and not 0 <= finite(returned) <= r["k"]:
            raise ValueError("mean returned lies outside attempted budget")
        reference = r["matched_noquery_mae"]
        if reference is not None and (finite(reference) < 0 or r["cells"] == 0):
            raise ValueError("negative or unsupported matched no-query MAE")
        row = [integer(r["k"]), DASH if returned is None else num(returned, 2),
               *(integer(r[col]) for col in ("tasks", "cells", "rows", "families")),
               DASH if reference is None else num(reference, 2)]
        if extras:
            row.extend([integer(r["episodes"]), DASH if r["tail_mae"] is None else num(r["tail_mae"], 2)])
        rows.append(row)
    headings = ["$k$", r"\shortstack[r]{Mean\\returned}", "Tasks", "Cells", "Models", "Families",
                r"\shortstack[r]{No-query\\MAE}"]
    if extras:
        headings.extend([r"\shortstack[r]{Target\\episodes}", r"\shortstack[r]{Tail\\MAE}"])
    return fragment("r" * len(headings), headings, [(None, rows)])


BUILD = {"controlled": controlled, "budget_support": support}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="projection of validated result summary; see README")
    parser.add_argument("output", type=Path, help="destination .tex fragment (no float or caption)")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".tex":
        parser.error("output must be a .tex fragment")
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    provenance = text(payload["source"])
    result = BUILD[payload["kind"]](payload)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(f"% Source: {provenance}\n{result}", encoding="utf-8")


if __name__ == "__main__":
    main()
