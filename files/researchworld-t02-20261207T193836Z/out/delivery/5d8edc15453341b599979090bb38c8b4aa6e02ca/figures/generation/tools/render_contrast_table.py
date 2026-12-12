#!/usr/bin/env python3
"""Render the two-clock contrast table from an analysis-keyed display ledger.

Inputs must already contain the executed, paired estimates and interval endpoints
on the fraction-of-H scale. This is a renderer, not an estimator or classifier.
Use --help for invocation and the project README for the ledger schema.
"""

import argparse
from decimal import Decimal, ROUND_HALF_EVEN
import json
from pathlib import Path
import sys


# Ordered, fixed key → LaTeX label. The dagger names a derived bound, not a
# sixth registered primary-family calibration. No dynamic labels enter TeX.
GROUPS = (
    ("Primary regime (full cohort)", (
        ("native.wait", r"Wide $-$ narrow: waiting $L$"),
        ("native.fit", r"Wide $-$ narrow: capped fit $F^*$"),
        ("native.generalize", r"Wide $-$ narrow: capped holdout $G^*$"),
        ("native.order", r"Wide $-$ narrow: ordering correction"),
        ("native.nonfit", r"Wide $-$ narrow: non-fit remainder$^\dagger$"),
        ("fork.generalize", r"Fit-triggered $-$ continued: capped $G^*$"),
    )),
    ("Primary coverage (paired subset)", (
        ("coverage.native_primary", r"Wide $-$ narrow: waiting $L$"),
        ("coverage.fork_primary", r"Fit-triggered $-$ continued: capped $G^*$"),
    )),
    ("Higher coverage (same paired subset)", (
        ("coverage.native_high", r"Wide $-$ narrow: waiting $L$"),
        ("coverage.fork_high", r"Fit-triggered $-$ continued: capped $G^*$"),
    )),
    ("Higher minus primary coverage (paired)", (
        ("coverage.native_difference", r"Change in native effect on $L$"),
        ("coverage.fork_difference", r"Change in fork effect on $G^*$"),
    )),
)
LABELS = {key: label for _, rows in GROUPS for key, label in rows}
STATUS_TEXT = {
    "missing": "Missing", "failed": "Failed", "not_run": "Not run",
    "not_applicable": "Not applicable", "undefined": "Undefined",
}


def signed_pp(value):
    """Display emphatic sign except for a value that rounds to zero."""
    x = (100 * value).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)
    return "0.00" if x.is_zero() else f"{x:+.2f}"


def number(value):
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise ValueError(f"expected JSON number, got {value!r}")
    value = Decimal(value)
    if not value.is_finite():
        raise ValueError(f"nonfinite result {value!r}")
    return value


def text_field(row, field):
    value = row[field]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"missing {field}")
    return value


def render(ledger):
    text_field(ledger, "snapshot")
    if ledger["scale"] != "fraction_of_horizon":
        raise ValueError("table requires fraction-of-horizon inputs (not percentage points)")
    rows = {}
    for row in ledger["rows"]:
        key = row["key"]
        if key not in LABELS or key in rows:
            raise ValueError(f"off-grid or duplicate table key: {key}")
        rows[key] = row
    if missing := LABELS.keys() - rows.keys():
        raise ValueError(f"missing table rows, state status explicitly: {', '.join(sorted(missing))}")
    result = [r"\begin{tabular}{@{}lrr@{}}", r"\hline",
              r"Contrast / endpoint & Shift [interval], pp of $H$ & Pairs \\", r"\hline"]
    for group, keys in GROUPS:
        result.append(r"\multicolumn{3}{@{}l}{\textit{" + group + r"}} \\")
        for key, label in keys:
            try:
                cells = row_cells(rows[key])
            except (KeyError, ValueError, TypeError) as err:
                raise ValueError(f"{key}: {err}") from err
            result.append(label + " & " + " & ".join(cells) + r" \\")
    return "\n".join([*result, r"\hline", r"\end{tabular}", ""])


def row_cells(row):
    text_field(row, "source_key")
    assigned, observed = row["n_assigned"], row["n_observed"]
    if type(assigned) is not int or assigned < 0:
        raise ValueError("n_assigned must be a nonnegative integer")
    if observed is not None and (type(observed) is not int or not 0 <= observed <= assigned):
        raise ValueError("n_observed must be null or an integer in [0, n_assigned]")
    support = f"{observed if observed is not None else '--'}/{assigned}"
    status = row["status"]
    estimate, lo, hi = (row[k] for k in ("estimate", "lower", "upper"))
    if status in STATUS_TEXT:
        if any(x is not None for x in (estimate, lo, hi, row["interval"])):
            raise ValueError("non-numeric status must not carry a result or interval")
        text_field(row, "reason")
        return (STATUS_TEXT[status], support)
    if status not in {"measured", "bounded"} or assigned == 0:
        raise ValueError("bad status or empty assignment for reported interval")

    interval = row["interval"]
    text_field(interval, "method")
    scope = text_field(interval, "scope")
    if scope not in {"simultaneous", "pointwise", "deterministic"}:
        raise ValueError("invalid interval scope")
    if scope == "deterministic":
        if interval["level"] is not None:
            raise ValueError("deterministic bound cannot carry a confidence level")
    elif not 0 < number(interval["level"]) < 1:
        raise ValueError("confidence level must be in (0,1)")
    lo, hi = number(lo), number(hi)
    if lo > hi:
        raise ValueError("reversed interval endpoints")
    segment = rf"$[{signed_pp(lo)},\,{signed_pp(hi)}]$"
    if status == "bounded":
        if estimate is not None:
            raise ValueError("bounded-only results must not impute a point estimate")
        return (segment, support)
    if not observed:
        raise ValueError("point estimate requires observed pairs")
    return (f"${signed_pp(number(estimate))}$ {segment}", support)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("output", type=Path, help="literal .tex table body")
    args = parser.parse_args()
    try:
        ledger = json.loads(args.ledger.read_text(encoding="utf-8"), parse_float=Decimal)
        body = render(ledger)
        args.output.write_text(body, encoding="utf-8")
    except (KeyError, ValueError, TypeError, OSError) as err:
        print(f"contrast table: {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
