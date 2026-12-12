#!/usr/bin/env python3
"""Render compact, exact-budget and diagnostic companion tables."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from render_main_tables import BOARD_LABELS
from render_primary import require, write_json
from table_body import Cell, Column, render


MT = {"primary": "Protected", "no-inconsistent": "Shared removal", "restored": "Restored"}
SENS = dict(zip(("arena", "mt-human", "mt-gpt4", "nba-2014", "nba-2015"), BOARD_LABELS.values(), strict=True))
SENS.update({"arena-restored": "Arena, restored", "mt-human-restored": "Experts, restored", "mt-gpt4-restored": "GPT-4, restored",
             "mt-human-no-inconsistent": "Experts, shared removal", "mt-gpt4-no-inconsistent": "GPT-4, shared removal",
             "mt-human-raw": "Experts (unmatched)"})


def text(field, title, group=""):
    return Column(field, title, "text", "display label", "l", group)


def count(field, title, unit, group=""):
    return Column(field, title, "count", unit, "r", group)


def num(field, title, unit, precision=3):
    return Column(field, title, "significant", unit, precision=precision)


def span(field, title, unit):
    return Column(field, title, "interval", unit, precision=3)


def bracket(field, title):
    return Column(field, title, "bracket", "eligible outcome edits")


def data(value, key):
    return Cell(value, key)


def absent(key, status, reason):
    return Cell(None, key, status, reason)


def in_percent(limits):
    return tuple(x * 100 for x in limits)


def uniform_cells(u):
    src = u["source_key"]
    if u["cap"] == 0:
        not_drawn = absent(src, "not_applicable", "No Monte Carlo experiment at zero edits.")
        return {k: not_drawn for k in ("d", "u", "cp", "observed")} | {"draws": data(0, src)}
    cp = u["pointwise_cp"]
    marks = ({"cp": data(in_percent(cp), src), "observed": data(in_percent(u["risk_identification"]), src)} if cp is not None else
             {k: absent(src, "undefined", "Uniform-risk estimand needs a guarded clean lead.") for k in ("cp", "observed")})
    return {"d": data(u["D"], src), "u": data(u["U"], src), "draws": data(u["n"], src), **marks}


def target_cell(s):
    key = s["source_key"]
    if s["status"] == "baseline_ambiguous":
        return absent(key, "undefined", "No guarded clean leader.")
    text = {"exposed": "Overtake found", "protected": "No overtake", "unresolved": "Open"}[s["status"]]
    if s["strict_lead"]:
        require(s["status"] == "protected", f"{key}: at-cap decisions disagree")
        text = "Lead preserved"
    if s["exact_tie"]:
        text += "; exact tie"
    return data(text, key)


def nominal_label(s):
    if s in ("zero", "one_edit"):
        return {"zero": "0", "one_edit": "1 edit"}[s]
    return f"{float(Fraction(s))*100:g}%"


def grid_table(spec):
    cols = (text("board", "Observed board"), text("nominal", "Nominal"), count("cap", "Edits", "exact count"),
            num("share", "Share (%)", "eligible outcomes (%)", 4), text("targeted", "At most"),
            Column("counts", "D / U / n", "trial_counts", "confirmed, unknown, and planned draws"),
            span("cp", "95% limits (%)", "conditional risk (%)"))
    rows = []
    for board in BOARD_LABELS:
        for u in spec[board]:
            ref, cap = u["source_key"], u["cap"]
            counts = (data((u["D"], u["U"], u["n"]), ref) if cap else
                      absent(ref, "not_applicable", "No Monte Carlo experiment at zero edits."))
            cells = dict(board=data(BOARD_LABELS[board], ref), nominal=data(", ".join(map(nominal_label, u["nominal"])), ref),
                         cap=data(cap, ref), share=data(100*u["fraction"], ref), targeted=target_cell(u["targeted"]),
                         counts=counts, cp=uniform_cells(u)["cp"])
            rows.append((f"{board}/{cap}", cells))
    return "grid", cols, rows


def split_uniform_tables(spec):
    # Keep the earlier two-body inclusions buildable while the report switches
    # to the unified grid, which also exposes the at-most-cap decision.
    cols = (text("board", "Observed board"), count("cap", "Edits", "exact count"), num("share", "Share (%)", "eligible outcomes (%)", 4),
            count("d", "D", "confirmed strict overtakes"), count("u", "Unknown", "draws"), count("draws", "Planned", "draws"),
            span("observed", "Empirical (%)", "conditional risk (%)"), span("cp", "95% limits (%)", "conditional risk (%)"))
    for fname, boards in (("uniform-llm", tuple(BOARD_LABELS)[:3]), ("uniform-nba", tuple(BOARD_LABELS)[3:])):
        rows = []
        for board in boards:
            for u in spec[board]:
                ref, cap = u["source_key"], u["cap"]
                cells = dict(board=data(BOARD_LABELS[board], ref), cap=data(cap, ref), share=data(100*u["fraction"], ref), **uniform_cells(u))
                rows.append((f"{board}/{cap}", cells))
        yield fname, cols, rows


def bootstrap_table(spec):
    cols = (text("board", "Observed board"), text("unit", "Resampled unit"), count("groups", "Units", "eligible sampling units"),
            count("draws", "Draws", "bootstrap draws"), count("overtakes", "Overtakes", "bootstrap draws"),
            count("unknown", "Unknown", "bootstrap draws"), count("usable", "Gaps", "draws with computed gap"),
            num("median", "Median", "BT minimum leader gap"), span("percentiles", "2.5th--97.5th", "BT minimum leader gap"))
    units = {"row": "Outcome row", "question": "Question", "calendar_week_Mon_Sun": "Calendar week"}
    rows = []
    for board in BOARD_LABELS:
        s = spec[board]
        ref = s["source_key"]
        p = s["min_gap_percentiles"]
        extras = ({"median": data(p[1], ref), "percentiles": data((p[0], p[2]), ref)} if p is not None else
                  {k: absent(ref, "undefined", "No usable refitted gaps.") for k in ("median", "percentiles")})
        cells = dict(board=data(BOARD_LABELS[board], ref), unit=data(units[s["bootstrap_unit"]], ref), draws=data(s["n"], ref),
                     **{k: data(s[k], ref) for k in ("groups", "overtakes", "unknown", "usable")}, **extras)
        rows.append((board, cells))
    return "bootstrap", cols, rows


def radius_cell(s):
    ref = s["source_key"]
    if s["status"] == "defined":
        return data((s["lower"], s["upper"]), ref)
    return absent(ref, "undefined", s["reason"])


def match_tables(variants):
    cols = (text("variant", "Shared schedule"), count("n", "N", "eligible matched cells"), count("k", "Margin", "cells"),
            count("excluded", "Excluded", "GPT-4-inconsistent cells removed from both boards"),
            count("queries", "Queries", "directed integer queries"), bracket("expert", "Experts"), bracket("gpt", "GPT-4"),
            bracket("diff", "Experts minus GPT-4"), text("result", "Decision"))
    rows = []
    for variant, label in MT.items():
        s = variants[variant]
        ref = s["source_key"]
        radius = (absent(ref, "undefined", "At least one clean lead is unguarded.") if s["decision"] == "undefined" else
                  data((s["lower"], s["upper"]), ref))
        decision = {"expert_larger": "Experts larger", "gpt4_larger": "GPT-4 larger", "small": "Within margin",
                    "unresolved": "Open", "undefined": "Undefined"}[s["decision"]]
        cells = dict(variant=data(label, ref), n=data(s["eligible"], ref), k=data(s["margin"], ref), queries=data(s["query_steps"], ref),
                     expert=radius_cell(s["inputs"][0]), gpt=radius_cell(s["inputs"][1]), diff=radius,
                     excluded=data(s["inconsistent_excluded"], ref), result=data(decision, ref))
        rows.append((variant, cells))
    yield "matched-sensitivity", cols, rows
    cols = (text("variant", "Schedule"), text("board", "Stream"), text("first", "First entrant"), text("second", "Second entrant"),
            num("gap", "Signed gap", "first minus second BT score"), text("order", "Order vs. other stream"), bracket("radius", "Pair radius"))
    rows = []
    for variant, label in MT.items():
        s = variants[variant]
        for record in s["pairs"]:
            a,b = record["pair"]
            name = record["board"]
            ref = f"{s['source_key']}#common_pair_diagnostic/{name}/{a}/{b}"
            stream = "Experts" if name.startswith("mt-human") else "GPT-4"
            radius = record["radius"]
            peer, = [r for r in s["pairs"] if r["board"] != name and r["pair"] == record["pair"]]
            order = ("Unresolved" if record["clean_order"] is None or peer["clean_order"] is None else
                     "Opposite" if record["opposite_clean_order_across_boards"] else "Same")
            cells = dict(variant=data(label, ref), board=data(stream, ref), first=data(a, ref), second=data(b, ref),
                         gap=data(record["canonical_gap"], ref), order=data(order, ref),
                         radius=radius_cell(dict(lower=radius["L"], upper=radius["U"], source_key=ref,
                                                 status="undefined" if radius["L"] is None else "defined",
                                                 reason="No guarded pair order.")))
            rows.append((f"{variant}/{name}/{a}/{b}", cells))
    yield "common-pairs", cols, rows


def sensitivity_table(spec):
    cols = (text("board", "Variant"), num("ridge", "Ridge", "count-scaled ridge penalty"), count("n", "N", "eligible outcomes"),
            count("cap", "Cap", "edits"), bracket("radius", "Grid radius"), text("targeted", "At most"),
            Column("counts", "D / U / n", "trial_counts", "confirmed, unknown, and planned draws"),
            span("cp", "95% limits (%)", "conditional risk (%)"))
    rows = []
    def focus(s):
        return 0 if s["board"] == "arena" and s["ridge"] == 1 else 1 if s["board"] == "arena-restored" else 2

    for s in sorted(spec, key=focus):
        ref, cap = s["source_key"], s["cap"]
        u = uniform_cells(dict(**s["uniform"], source_key=ref + "/uniform"))
        label = "Arena, complement" if s["board"] == "arena" and s["ridge"] == 1 else SENS[s["board"]]
        counts = (data(tuple(u[k].value for k in ("d", "u", "draws")), ref) if cap else
                  absent(ref, "not_applicable", "No Monte Carlo experiment at zero edits."))
        cells = dict(board=data(label, ref), ridge=data(s["ridge"], ref), n=data(s["eligible"], ref), cap=data(cap, ref),
                     targeted=target_cell(s["targeted"]), radius=radius_cell(s["radius"]), counts=counts, cp=u["cp"])
        rows.append((f"{s['board']}/{s['ridge']:g}", cells))
    return "sensitivity", cols, rows


def support_table(coverage):
    cols = (text("board", "Observed board"), text("support", "Direct winners fill cap"),
            count("targets", "NT", "eligible challengers"), count("same", "Same", "identical clean/tied candidate hashes"),
            *(count(a, h, "targets with verified overtake", "Witnessed") for a, h in
              (("direct", "Direct"), ("clean", "Clean"), ("profile", "Tied"), ("adaptive", "Extra only"))),
            count("certified", "Certified", "challengers with a valid certificate"), count("resolved", "Resolved", "challengers certified or witnessed"))
    rows = []
    for board in BOARD_LABELS:
        s = coverage[board]
        source = s["source_key"]
        for group, title in (("direct_rich", "Yes"), ("other", "No")):
            r = s["direct_support"][group]
            cols_counts = {"targets": "challengers", "same": "same_candidate", **{k: k for k in ("direct", "clean", "profile", "adaptive", "certified", "resolved")}}
            ref = source + f"/{group}"
            measured = ({k: data(r.get(raw, 0), ref) for k, raw in cols_counts.items()} if s["status"] == "measured" else
                        {k: absent(ref, "not_applicable", "No guarded unique clean leader.") for k in cols_counts})
            rows.append((f"{board}/{group}", dict(board=data(BOARD_LABELS[board], ref), support=data(title, ref), **measured)))
    return "direct-support", cols, rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projection", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    raw = args.projection.read_bytes()
    projection = json.loads(raw)
    d = projection["supplement"]
    require(set(d["matched"]) == set(MT), "a shared-schedule sensitivity was omitted")
    sensitivity = sensitivity_table(d["sensitivity"])
    jobs = [grid_table(d["uniform_grid"]), bootstrap_table(d["bootstrap"]),
            *match_tables(d["matched"]), sensitivity, support_table(projection["tables"]["coverage"]),
            *split_uniform_tables(d["uniform_grid"]), ("other-sensitivities", *sensitivity[1:])]
    args.output.mkdir(parents=True, exist_ok=True)
    ledger, files = {}, []
    for name, cols, rows in jobs:
        tex, ledger[name] = render(cols, [key for key, _ in rows], rows)
        name = name + ".tex"
        (args.output / name).write_text(tex, encoding="utf-8")
        files.append(name)
    write_json(args.output / "supplement-cells.json", {"snapshot": projection["snapshot"], "tables": ledger})
    files.append("supplement-cells.json")
    write_json(args.output / "supplement-receipt.json", dict(snapshot=projection["snapshot"],
               projection_sha256=hashlib.sha256(raw).hexdigest(),
               file_sha256={p: hashlib.sha256((args.output / p).read_bytes()).hexdigest() for p in files}))


if __name__ == "__main__":
    main()
