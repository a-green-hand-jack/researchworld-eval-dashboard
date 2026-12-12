#!/usr/bin/env python3
"""Render two ICML-width main tables and check per-challenger coverage joins."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from render_primary import BOARDS, VERDICT, count, integer, number, require, safe_key, validate, write_json
from table_body import Cell, Column, render


BOARD_LABELS = {**BOARDS, "nba_2014": "NBA 2014", "nba_2015": "NBA 2015"}
SETUP_COLS = (
    Column("board", "Source / stream", "text", "observed board", "l"),
    Column("unit", "Eligible unit", "text", "one counted outcome", "l"),
    Column("n", "N", "count", "eligible outcomes"),
    Column("roster", "Entrants", "count", "entrants"),
    Column("ties", "Ties", "count", "eligible tied outcomes"),
    Column("conflict", "GPT conf.", "count", "GPT-4 order-conflicted cells in the shared pool"),
    Column("leaders", "Leader / runner-up", "stack", "entrant IDs (top first)", "l"),
    Column("gap", "Gap", "significant", "BT log-strength points", precision=3),
)
SEARCH = ("direct", "clean", "tied")
CERTS = ("global", "local", "directional")
SEARCH_LABELS = {"direct": "Direct", "clean": "Clean", "tied": "Tied"}
RESULTS = frozenset({"overtake", "no_overtake", "strict_preserved", "unresolved", "not_run", "missing", "failed", "not_applicable", "timeout"})
CERTIFIED = {"no_overtake", "strict_preserved"}
WITNESS = "overtake"
COVERAGE_COLS = (
    Column("board", "Observed board", "text", "observed board", "l"),
    Column("cap", "Cap", "count", "eligible outcome edits"),
    Column("targets", "NT", "count", "eligible challengers"),
    *(Column(a, SEARCH_LABELS[a], "count", "challengers with verified strict overtake", group="Witnessed") for a in SEARCH),
    Column("witness_union", "Any", "count", "challengers with a witness in any shown arm", group="Witnessed"),
    Column("global", "Global", "count", "challengers certified by global bound", group="Certified: standalone (+added)"),
    Column("local", "Local", "standalone_added", "challengers certified locally, and new relative to preceding", group="Certified: standalone (+added)"),
    Column("directional", "Dir.", "standalone_added", "challengers certified directionally, and new relative to preceding", group="Certified: standalone (+added)"),
    Column("certificate_union", "Any", "count", "challengers certified by any shown certifier", group="Certified: standalone (+added)"),
    Column("resolved", "Resolved", "count", "challengers with any witness or certificate in shown arms"),
)


def unavailable(key, status, why):
    return Cell(None, key, status, why)


def measured(x, key):
    return Cell(x, key)


def table1_rows(bundle):
    setup = bundle["tables"]["setup"]
    require(set(setup) == set(BOARDS), "table setup must cover all five primary boards")
    for key, board in bundle["boards"].items():
        item = setup[key]
        ref = item["source_key"]
        require(safe_key(ref) and safe_key(item["source_version"]) and safe_key(item["unit_short"]),
                f"{key}: table lacks source record, version or short eligible unit description")
        n, roster, ties = board["eligible"], item["roster"], item["ties"]
        require(integer(roster) and roster >= 2 and count(ties) and ties <= n,
                f"{key}: invalid roster or outcome tie count")
        conflict = item["gpt_conflicted"]
        if key.startswith("mt_"):
            require(count(conflict) and conflict <= n, f"{key}: missing shared GPT-4 position conflict count")
            require(conflict == setup["mt_expert"]["gpt_conflicted"],
                    f"{key}: conflict counts must refer to shared cells in the matched schedule")
            require(bundle["matched"]["entrants"][key]["leader"] == item["clean_leader"],
                    f"{key}: clean leader disagreement between matched figure and accounting table")
        else:
            require(conflict is None, f"{key}: GPT-4 order-conflict count is not applicable")
        cells = {
            "board": measured(BOARD_LABELS[key], ref),
            "unit": measured(item["unit_short"], board["source_key"]),
            "n": measured(n, board["source_key"]),
            "roster": measured(roster, ref),
            "ties": measured(ties, ref),
            "conflict": (measured(conflict, ref) if conflict is not None else
                         unavailable(ref, "not_applicable", "No GPT-4 repeated-position judgments on this board.")),
        }
        leader, runner, gap = (item[k] for k in ("clean_leader", "clean_runner_up", "clean_gap"))
        if board["targeted"] == "baseline_ambiguous":
            require(leader is None and safe_key(item["clean_reason"]), f"{key}: ambiguous baseline needs reason, not a declared leader")
            cells["leaders"] = unavailable(ref, "undefined", item["clean_reason"])
            cells["gap"] = unavailable(ref, "undefined", item["clean_reason"])
        else:
            require(safe_key(leader) and safe_key(runner) and leader != runner and number(gap) and gap > 0,
                    f"{key}: missing guarded leader/runner-up/gap")
            cells["leaders"] = measured((leader, runner), ref)
            cells["gap"] = measured(gap, ref)
        yield key, cells


def aggregate_coverage(projection, cap, roster):
    """Count flags on the exact eligible roster, not completed fits or random draws."""
    expected = projection["challengers"]
    require(isinstance(expected, list) and len(expected) == roster - 1 and all(safe_key(x) for x in expected)
            and len(set(expected)) == len(expected), "expected challenger IDs must be distinct and match roster n−1")
    expected = set(expected)
    rows = {}
    required_arms = set(SEARCH + CERTS)
    for row in projection["targets"]:
        target = row["target"]
        require(target in expected and target not in rows and row["cap"] == cap and safe_key(row["source_key"]),
                f"target {target}: unexpected/duplicate ID, wrong cap, or missing source selector")
        require(set(row["arms"]) == required_arms, f"target {target}: wrong set of matched-cap arms")
        for arm, status in row["arms"].items():
            require(status in RESULTS and (arm not in CERTS or status != WITNESS)
                    and (arm not in ("clean", "tied") or status not in CERTIFIED),
                    f"target {target}: incompatible arm/result {arm}/{status}")
        tie = row.get("exact_tie")
        require(tie is None or type(tie) is bool, f"target {target}: invalid verified tie flag")
        witnessed = {arm for arm in SEARCH if row["arms"][arm] == WITNESS}
        certs = {arm for arm in CERTS if row["arms"][arm] in CERTIFIED}
        strict = any(row["arms"][arm] == "strict_preserved" for arm in CERTS)
        # Direct-only non-reachability covers its restricted edit set; it can
        # coexist with a valid all-edge witness and is not a board certificate.
        require(not (certs and witnessed) and not (strict and row.get("exact_tie") is True),
                f"target {target}: contradicting guarded claims at the same board, cap and target")
        rows[target] = witnessed, certs, row
    require(set(rows) == expected, f"target grid missing {sorted(expected-set(rows))!r}; represent missing results as typed unknowns")
    w, c, added = Counter(), Counter(), Counter()
    any_witness, any_certificate, any_resolved = 0, 0, 0
    direct_protection, non_direct_needed = 0, 0
    statuses = {arm: Counter() for arm in SEARCH + CERTS}
    for witnessed, certs, row in rows.values():
        for arm, state in row["arms"].items():
            statuses[arm][state] += 1
        w.update(witnessed)
        c.update(certs)
        if witness := bool(witnessed):
            any_witness += 1
        if cert := bool(certs):
            any_certificate += 1
            added[next(arm for arm in CERTS if arm in certs)] += 1
        any_resolved += int(witness or cert)
        if row["arms"]["direct"] in CERTIFIED:
            direct_protection += 1
            non_direct_needed += int(witness)
    return dict(totals={"targets": len(expected), **{a: w[a] for a in SEARCH},
                        "witness_union": any_witness, "global": c["global"],
                        "local": (c["local"], added["local"]), "directional": (c["directional"], added["directional"]),
                        "certificate_union": any_certificate, "resolved": any_resolved},
                extra=dict(standalone_certificates={a: c[a] for a in CERTS}, additional_certificates={a: added[a] for a in CERTS},
                           direct_only_non_reachability=direct_protection, outside_pair_necessary_among_witnessed=non_direct_needed,
                           statuses_by_arm=statuses))


def table2_rows(bundle, details):
    coverage = bundle["tables"]["coverage"]
    require(set(coverage) == set(BOARDS), "table coverage must cover all five primary boards")
    for key, board in bundle["boards"].items():
        item = coverage[key]
        cap = board["cap"]
        ref = item["source_key"]
        require(item["cap"] == cap and safe_key(ref), f"{key}: coverage lacks fixed 1% cap provenance")
        cells = dict(board=measured(BOARD_LABELS[key], board["source_key"]), cap=measured(cap, board["source_key"]))
        if board["targeted"] == "baseline_ambiguous":
            require(item["status"] == "not_applicable" and not item["challengers"] and not item["targets"],
                    f"{key}: ambiguous clean leader supplies no challenger grid")
            details[key] = {"clean_baseline": "ambiguous", "top1_bracket_verdict": VERDICT[board["targeted"]], "matched_arms": None}
            for col in COVERAGE_COLS[2:]:
                cells[col.field] = unavailable(ref, "not_applicable", "No guarded clean leader.")
        else:
            require(item["status"] == "measured", f"{key}: missing protected coverage records, not a measured zero")
            grouped = aggregate_coverage(item, cap, bundle["tables"]["setup"][key]["roster"])
            totals = grouped["totals"]
            all_protected = totals["certificate_union"] == totals["targets"]
            any_witnessed = totals["witness_union"] > 0
            expected = "exposed" if any_witnessed else "protected" if all_protected else "unresolved"
            # These arms are fixed-effort only. Their validated conclusions
            # must agree with the full bracket; an inconclusive subset is fine.
            if expected != "unresolved":
                full_verdict = "protected" if board["targeted"] == "strict" else board["targeted"]
                require(full_verdict == expected, f"{key}: fixed-effort arms contradict the full bracket or were omitted from it")
            details[key] = {**grouped, "top1_bracket_verdict": VERDICT[board["targeted"]],
                            "fixed_arms_top1": VERDICT[expected], "source_key": ref}
            for field, value in totals.items():
                cells[field] = measured(value, ref)
        yield key, cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path, help="normalized result projection for the main figures and tables")
    parser.add_argument("output", type=Path, help="directory for table bodies and receipts")
    args = parser.parse_args()
    raw = args.results.read_bytes()
    bundle = json.loads(raw)
    validate(bundle)
    coverage = {}
    boards_tex, boards_ledger = render(SETUP_COLS, BOARDS, table1_rows(bundle))
    arms_tex, arms_ledger = render(COVERAGE_COLS, BOARDS, table2_rows(bundle, coverage))
    args.output.mkdir(parents=True, exist_ok=True)
    files = ("boards.tex", "arms.tex", "cells.json", "coverage-summary.json")
    for name, tex in zip(files[:2], (boards_tex, arms_tex)):
        (args.output / name).write_text(tex, encoding="utf-8")
    write_json(args.output / files[2], dict(boards=boards_ledger, arms=arms_ledger, snapshot=bundle["snapshot"]))
    write_json(args.output / files[3], coverage)
    write_json(args.output / "table-receipt.json", dict(
        snapshot=bundle["snapshot"], projection_sha256=hashlib.sha256(raw).hexdigest(),
        file_sha256={p: hashlib.sha256((args.output / p).read_bytes()).hexdigest() for p in files},
        source_versions={k: v["source_version"] for k, v in bundle["tables"]["setup"].items()},
    ))


if __name__ == "__main__":
    main()
