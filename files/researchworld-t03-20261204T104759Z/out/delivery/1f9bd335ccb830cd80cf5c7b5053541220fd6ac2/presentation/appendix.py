"""Format analysis-owned CSV aggregates into checkable appendix tables.

These functions select and format rows; they do not recompute any rates,
intervals, oracle values, policy thresholds, or decisions.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from render import fmt_percent, table


CELLS = (("german", "rf", "probability"), ("german", "boost", "raw_margin"),
         ("acs", "rf", "probability"), ("acs", "boost", "raw_margin"), ("acs", "mlp", "raw_margin"))
METHODS = {"antithetic": "Antithetic", "kernel_default": "KernelSHAP", "kernel_wls": "Kernel WLS",
           "leverage_fixed": "LeverageSHAP"}
CELLS_DISPLAY = {"german_rf": "German RF", "german_boost": "German Boost", "acs_rf": "ACS RF",
                 "acs_boost": "ACS Boost", "acs_mlp": "ACS MLP"}
MIDDLE = 8


def read(directory, name):
    with (directory / f"{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def by(rows, **query):
    keys = query.items()
    return [r for r in rows if all(r[k] == str(v) for k, v in keys)]


def cell(rows, key):
    return by(rows, **dict(zip(("dataset", "model", "scale"), key)))


def select(rows, **query):
    result = by(rows, **query)
    if len(result) != 1:
        raise ValueError(f"Expected one measured row, got {len(result)} for {query}")
    return result[0]


def number(row, key):
    v = row[key]
    return float(v) if v and math.isfinite(float(v)) else None


def amount(row, key, digits=0):
    v = number(row, key)
    return "--" if v is None else format(v, f",.{digits}f")


def scientific(row, key):
    v = number(row, key)
    return "--" if v is None else f"{v:.2g}"


def estimate(row, key):
    kind = row.get(key + "_interval") or None
    return {"estimate": number(row, key), "lower": number(row, key + "_lo"), "upper": number(row, key + "_hi"),
            "interval_kind": kind, "note": kind or "unsupported"}


def pct(row, key, *, diff=False, interval=True):
    if not interval:
        p = number(row, key)
        return "--" if p is None else f"{100 * p:.1f}"
    return fmt_percent(estimate(row, key), difference=diff)


def add_paired_verifiers(payload, source):
    """Attach the two measured verifier controls to the existing paired table."""
    section = payload["fixed_budget"]
    focal = by(cell(read(source, "policy_contrasts"), CELLS[3]), p=MIDDLE, method="antithetic",
               reference_policy="split_half")
    for p, label in (("gh_membership", "Rank verifier"), ("gh_signed", "Rank + sign")):
        r = select(focal, policy=p)
        section["paired_contrasts"].append(dict(label=f"{label} − split-half", coverage=estimate(r, "coverage_delta"),
                                                 risk=estimate(r, "risk_delta")))
    return payload


def print_tables(source: Path, out: Path, prov: str):
    acc = read(source, "accuracy")
    cost = read(source, "cost")
    tiers = read(source, "tier")
    mdl = read(source, "models")
    numerics, double, lat, exact = [], [], [], []
    doubles = read(source, "double_cost")
    exact_routes = read(source, "oracle_cost")
    for key in CELLS:
        ident = "_".join(key[:2])
        rows, slack, spent = [], [], []
        for p in (2, MIDDLE, 24):
            for method, label in METHODS.items():
                r = select(cell(acc, key), p=p, method=method)
                c = select(cell(cost, key), p=p, method=method)
                q = amount(r, "booked_masks")
                if amount(c, "booked_masks") != q:
                    raise ValueError(f"Mismatched cost and accuracy caps in {ident}, {method}, {p}")
                state = {"reliable": "yes", "unreliable": "no", "unresolved": "?"}[r["decision_10"]]
                summary = f"{r['dedicated_wrong_signed']}+{r['dedicated_nonemission']}/{r['dedicated_n']}"
                rows.append((label, q, summary, pct(r, "dedicated_failure"), pct(r, "repeat_failure"), state))
                slack.append((label, q, pct(r, "unsigned_failure"), pct(r, "fail_tol_01"), pct(r, "fail_tol_05")))
                spent.append((label, q, amount(c, "unique_masks_p50", 1), amount(c, "predictor_rows_p50", 1),
                              amount(c, "wall_ms_p50", 1), amount(c, "wall_ms_p95", 1), amount(c, "failed")))
        table(out / f"one-shot-{ident}.tex", prov, "lrrrrr",
              ("Method", "Cap", "Wrong+miss/N", "Dedicated (%)", "Repeats (%)", "Reliable?"), rows, gap_pt=4)
        table(out / f"endpoint-sensitivity-{ident}.tex", prov, "lrrrr",
              ("Method", "Cap", "Unsigned (%)", "1% IQR (%)", "5% IQR (%)"), slack)
        table(out / f"uncached-cost-{ident}.tex", prov, "lrrrrrr",
              ("Method", "Cap", "Masks", "Rows", "p50 (ms)", "p95 (ms)", "Failed"), spent)
        label = CELLS_DISPLAY[ident]
        r = select(cell(exact_routes, key))
        exact.append((label, {"grouped_leaf": "Grouped leaf", "exhaustive": "Exhaustive"}[r["primary_route"]],
                      amount(r, "n_cases"), amount(r, "primary_ms_p50", 1), amount(r, "primary_ms_p95", 1),
                      amount(r, "grouped_ms_p50", 1), amount(r, "grouped_ms_p95", 1)))
        r = select(cell(mdl, key))
        numerics.append((label, amount(r, "test"), amount(r, "numeric_ties_n"), amount(r, "selected_zero_n"),
                         amount(r, "near_boundary_within_01_n"), amount(r, "near_boundary_within_05_n"),
                         amount(r, "reference_validation_window_cases")))
        for m, mlabel in METHODS.items():
            r = select(cell(tiers, key), method=m)
            lat.append((label, mlabel, amount(r, "booked_masks"), amount(r, "tier_ms"),
                        amount(r, "realized_p95_ms", 1), pct(r, "dedicated_failure")))
        for shared, timing in ((False, "Separate"), (True, "Reuse")):
            r = select(cell(doubles, key), p=MIDDLE, endpoints_shared=shared)
            double.append((label, timing, amount(r, "n_cases"), amount(r, "booked_masks"), amount(r, "rows_p50", 1),
                           amount(r, "wall_ms_p50", 1), amount(r, "wall_ms_p95", 1)))
    table(out / "oracle-boundary-counts.tex", prov, "lrrrrrr",
          ("Setting", "Cases", "Ties", "Zeros", "Gap ≤1% IQR", "Gap ≤5% IQR", "Oracle window"), numerics)
    for group, rows in (("german", lat[:8]), ("acs", lat[8:])):
        table(out / f"latency-tier-{group}.tex", prov, "llrrrr",
              ("Setting", "Method", "Cap", "Tier (ms)", "Test p95 (ms)", "Failure (%)"), rows)
    table(out / "two-request-cost.tex", prov, "llrrrrr",
          ("Setting", "Endpoints", "Cases", "Cap", "Rows p50", "ms p50", "ms p95"), double)
    table(out / "uncached-exact-cost.tex", prov, "llrrrrr",
          ("Setting", "Primary route", "Cases", "p50", "p95", "Leaf p50", "Leaf p95"), exact)

    focal = CELLS[3]
    modes = by(cell(read(source, "modal"), focal), p=MIDDLE, method="antithetic")
    labels = {"signed_displays": "Signed displays", "verified_unsigned_risk": "Verified unsigned",
              "verified_unsigned_joint": "Joint unsigned"}
    vals, counts = [], []
    for metric, name in labels.items():
        r = select(modes, metric=metric)
        vals.append((name, amount(r, "denominator"), pct(r, "exact_risk"), pct(r, "proxy_risk"), pct(r, "delta", diff=True)))
        counts.append((name, amount(r, "vote_valid_cases"), amount(r, "proxy_no_vote_cases"), amount(r, "tied_mode_cases"),
                       amount(r, "mode_wrong_cases"), f"{r['vote_min']}–{r['vote_max']}"))
    table(out / "focal-modal-rates.tex", prov, "lrrrr",
          ("Metric", "N", "Exact (%)", "Mode (%)", "Mode − exact (pp)"), vals, gap_pt=4)
    table(out / "focal-modal-support.tex", prov, "lrrrrr",
          ("Metric", "Valid cases", "No votes", "Ties", "Wrong proxy", "Valid votes"), counts)

    policy_points = read(source, "policy_points")
    points = by(cell(policy_points, focal), p=MIDDLE, method="antithetic")
    working = []
    verdict = {"useful": "Pass", "not_demonstrated": "Unresolved", "misses_target": "Misses"}
    for key in CELLS:
        rows = by(cell(policy_points, key), p=MIDDLE, method="antithetic")
        base = select(rows, policy="always")
        buffer = select(rows, policy="contrast_65")
        working.append((CELLS_DISPLAY["_".join(key[:2])], verdict[base["decision"]],
                        pct(buffer, "dedicated_coverage"), pct(buffer, "dedicated_risk"), verdict[buffer["decision"]]))
    table(out / "policy-buffered-mid-cap.tex", prov, "llrrl", ("Setting", "Always", "Gate coverage (%)", "Gate risk (%)", "Gate"),
          working, gap_pt=4)
    rules = [select(points, policy=p) for p in ("gh_membership", "gh_signed")]
    checks = [(label, *(pct(r, metric) for r in rules)) for metric, label in (
        ("dedicated_coverage", "Coverage (%)"), ("dedicated_unsigned_risk", "Unsigned conditional risk (%)"),
        ("dedicated_unsigned_joint", "Unsigned joint loss (%)"), ("dedicated_risk", "Signed conditional risk (%)"))]
    table(out / "verifier-endpoints.tex", prov, "lrr", ("Outcome", "Rank verifier", "Rank + sign"), checks)

    r = select(read(source, "scale"))
    table(out / "score-scale.tex", prov, "lr",
          ("Outcome", "Estimate [95% interval]"),
          [(label, pct(r, field, diff=diff)) for label, field, diff in (
              ("Exact signed set changes between scores (%)", "oracle_change_rate", False),
              ("Raw-margin failure (%)", "raw_fail", False), ("Probability failure (%)", "prob_fail", False),
              ("Failure difference, probability − margin (pp)", "prob_minus_raw_failure", True))])

    bins = by(cell(read(source, "mechanism"), focal), p=MIDDLE, method="antithetic")
    rows = []
    for i in range(1, 5):
        r = select(bins, bin=i)
        rows.append((i, amount(r, "n_cases"), scientific(r, "margin_median"), scientific(r, "linf_median"),
                     pct(r, "failure", interval=False), pct(r, "dedicated_failure")))
    table(out / "focal-boundary-bins.tex", prov, "rrrrrr",
          ("Bin", "Cases", "Margin p50", "Error p50", "Repeats (%)", "Dedicated (%)"), rows)
