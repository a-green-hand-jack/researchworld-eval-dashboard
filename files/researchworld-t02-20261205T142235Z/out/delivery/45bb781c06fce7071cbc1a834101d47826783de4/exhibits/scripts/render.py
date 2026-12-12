#!/usr/bin/env python3
"""Regenerate exhibit PDFs and table bodies from the confirmation artifacts."""

import argparse
from collections import Counter
import json
from pathlib import Path

from appendix_tables import native_coverage, risk, scope, scope_matched, shuffled_fit, stage_diagnostics, strata
from native_panel import Pair, STATES, figure as native_figure
from native_traces import load_primary, plot as trace_figure
from plot_style import save_vector
from primary_table import render as primary_table
from results_io import flag, natural, number, one, rows, select
from stage_panel import make_stage_figure, stage_rows
import matplotlib.pyplot as plt


STATE_MAP = dict(zip(("completed_delay", "both_without_delay", "fit_only", "held_only", "neither", "failure"), STATES, strict=True))


def primary_pair_data(cases, paired, summary):
    spec = summary["spec"]
    narrow_arm, wide_arm = (f"native_{spec[key]}" for key in ("narrow", "wide"))
    cmp = dict(wave="primary", rule="primary", left_arm=narrow_arm, right_arm=wide_arm,
               comparison="wide_minus_narrow")
    pairs = select(paired, **cmp)
    if len(pairs) != summary["allocated_block_n"] or len({row["block"] for row in pairs}) != len(pairs):
        raise ValueError("primary pair ledger does not match the summary")
    lookup = {}
    states = {}
    cases = select(cases, wave="primary", rule="primary")
    for width in sorted(spec["grid_widths"]):
        arm = f"native_{width}"
        group = select(cases, arm=arm)
        counts = Counter(case["state"] for case in group)
        if set(counts) - STATE_MAP.keys():
            raise ValueError(f"unexpected horizon-state label for {arm}")
        info = summary["arms"][arm]
        if {row["block"] for row in group} != {row["block"] for row in pairs} or len(group) != info["n"]:
            raise ValueError(f"case ledger differs from allocated primary ledger: {arm}")
        if any(natural(row, "horizon") != spec["H"] for row in group):
            raise ValueError(f"primary case horizon differs from manifest: {arm}")
        if any(counts[state] != info["states"][state] for state in STATE_MAP):
            raise ValueError(f"case and summary state counts differ: {arm}")
        states[width] = {label: counts[key] for key, label in STATE_MAP.items()}
        for row in group:
            key = row["block"], arm
            if key in lookup:
                raise ValueError(f"duplicate case: {key}")
            lookup[key] = row
    points = {e: [] for e in ("F", "G")}
    for row in pairs:
        block = row["block"]
        left, right = (lookup[block, arm] for arm in (narrow_arm, wide_arm))
        if not flag(row, "both_arms_present") or left["split_sha256"] != right["split_sha256"]:
            raise ValueError(f"mismatched primary block: {block}")
        full = flag(row, "full_followup_both")
        if full != (flag(left, "full_followup") and flag(right, "full_followup")):
            raise ValueError(f"paired full-followup flag differs from cases: {block}")
        if full:
            for e in points:
                narrow, wide = number(left, e), number(right, e)
                if narrow is None or wide is None or number(row, f"delta_{e}") != wide - narrow:
                    raise ValueError(f"paired {e} difference disagrees with source cases for block {block}")
                a, b = (not flag(case, "event_" + e) for case in (left, right))
                # At the same numerical value H, a confirmed event stays filled.
                points[e].append(Pair(block, narrow, wide, a, b))
    full_expected = one(summary["contrasts_primary_rule"], comparison="wide_minus_narrow", endpoint="F")["pair_full_n"]
    if any(len(p) != full_expected for p in points.values()):
        raise ValueError("paired plot support differs from inferential support")
    return points, states


def validated_stage_audit(audits, early, late, decision):
    audits = select(audits, wave="stage")
    eligible = [row for row in audits if row["gate_status"] == "eligible"]
    by_status = dict(Counter(row["gate_status"] for row in audits))
    if len(audits) != natural(early, "allocated_n") or len({row["block"] for row in audits}) != len(audits):
        raise ValueError("unexpected number/identity of allocated intervention blocks")
    if len(eligible) != natural(late, "pair_present_n") or by_status != decision["gate_counts"]:
        raise ValueError("eligible stage ledger disagrees with analysis")
    active = sum(flag(row, "activity_05") for row in eligible)
    if active != decision["late_activity_n"]:
        raise ValueError("activity count disagrees with analysis")
    audit = {"early_equal": sum(number(row, "early_insertion_max_abs") == 0 for row in audits),
             "late_equal": sum(number(row, "late_insertion_max_abs") == 0 for row in eligible),
             "sham_ok": sum(natural(row, "sham_matched_checkpoints") > 0 for row in eligible),
             "active": active}
    return audit


def save(fig, path):
    save_vector(fig, path)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path, required=True)
    ap.add_argument("--results", type=Path, required=True)
    ap.add_argument("--traces", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--linear-to", type=int, help="symlog transition for traces and unzoomed native clock display")
    ap.add_argument("--fit-window", type=int, help="linear fit panel display limit (keeps all fitted pairs; held-out still through H)")
    ap.add_argument("--groups", choices=("primary", "stage", "traces", "scope"), nargs="+",
                    default=["primary", "stage", "traces", "scope"])
    args = ap.parse_args()
    results_summary = json.loads((args.results / "summary.json").read_text())
    summary = results_summary["waves"]
    manifest = json.loads(args.manifest.read_text())
    requested = set(args.groups)
    args.output.mkdir(parents=True, exist_ok=True)
    for group in requested & {"primary", "stage"}:
        wave = manifest["waves"][group]
        if summary[group]["mode"] != group or wave["mode"] != group:
            raise ValueError(f"requested wave is not {group} confirmation")
        if (manifest.get("default_spec", {}) | wave.get("override", {})) != summary[group]["spec"]:
            raise ValueError(f"manifest and result recipe differ: {group}")
    if requested & {"primary", "stage", "scope"}:
        contrasts = rows(args.results / "contrasts.csv")
    if requested & {"primary", "scope"}:
        cases, paired = (rows(args.results / name) for name in ("cases.csv", "paired.csv"))
    if "primary" in requested:
        s = summary["primary"]
        spec = s["spec"]
        points, counts = primary_pair_data(cases, paired, s)
        table = primary_table(contrasts, spec["narrow"], spec["wide"])
        fig = native_figure(spec["narrow"], spec["wide"], spec["H"], points["F"], points["G"], counts,
                            linear_to=args.linear_to if args.fit_window is None else None,
                            fit_window=args.fit_window)
        save(fig, args.output / "native_clocks.pdf")
        for name, body in {"primary_contrasts": table, "delay_rule_sensitivity": risk(contrasts, cases, paired),
                           "native_coverage": native_coverage(s)}.items():
            (args.output / f"{name}.tex").write_text(body, encoding="utf-8")
    if "stage" in requested:
        s = summary["stage"]
        early, late = stage_rows(contrasts, s["spec"]["narrow"])
        audits = rows(args.results / "stage_audit.csv")
        audit = validated_stage_audit(audits, early, late, s["decision"])
        diagnostic_table = stage_diagnostics(audits, s["decision"])
        fig = make_stage_figure(early, late, audit, horizon_l=s["spec"]["H"])
        save(fig, args.output / "stage_controls.pdf")
        (args.output / "stage_diagnostics.tex").write_text(diagnostic_table, encoding="utf-8")
    if "scope" in requested:
        tables = {"scope_clocks": scope(contrasts, summary, paired), "scope_matched": scope_matched(results_summary, contrasts),
                  "shuffled_fit": shuffled_fit(contrasts),
                  "terminal_strata": strata(cases, args.results / "curves.csv.gz", summary)}
        for key, table in tables.items():
            (args.output / f"{key}.tex").write_text(table, encoding="utf-8")
    if "traces" in requested:
        spec, data = load_primary(args.manifest, args.traces)
        for key in ("accuracy", "loss"):
            save(trace_figure(spec, data, key, linear_to=args.linear_to), args.output / f"native_{key}_traces.pdf")


if __name__ == "__main__":
    main()
