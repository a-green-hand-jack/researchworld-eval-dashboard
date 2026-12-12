#!/usr/bin/env python3
"""Render score-response, task/roster and conditional-at-optimum targeting diagnostics."""

import argparse
from collections import Counter, defaultdict
from dataclasses import replace
import json
from pathlib import Path
from statistics import fmean
from tempfile import TemporaryDirectory

from evidence import PAIR_FIELDS, RULES, pair_outcome
from read_audit import bool_num, cap_points, decode_case, int_num, read_csv, read_primary

CAPS = (2, 5, 10)
FRACTIONS = (5, 10, 20, 35, 50, 75)
SEEDS = (17, 29, 43, 71, 97)
ROSTERS = ("roster_0.25", "roster_0.5", "roster_0.75")


def by_scenario(source, board, ids, mode):
    results = {}
    keep = set(board.matched)
    for row in read_csv(source / f"{board.key}_{mode}.csv"):
        i, e = int_num(row["index"]), row["id"]
        if not 0 <= i < len(ids) or ids[i] != e or e not in keep:
            raise ValueError(f"{board.key}/{mode}: case identity outside cohort: {row}")
        om = int_num(row["omitted_task"])
        use = board if mode != "omit" else replace(board, tasks=board.tasks-1)
        valid_om = 0 <= om < board.tasks if mode == "omit" else om == -1
        if not valid_om:
            raise ValueError(f"{board.key}/{mode}: invalid omitted task: {row}")
        case = decode_case(row, use)
        key = row["scenario"], case.cap, case.rule, int_num(row["seed"]), om, e
        if key in results or case.status == "unresolved":
            raise ValueError(f"{board.key}/{mode}: duplicate or unresolved sensitivity case: {row}")
        results[key] = case
    return results


def versions(results, sc, cap, rule, board, seed=-1, omit=-1):
    return tuple(results[sc, cap, rule, seed, omit, e] for e in board.matched)


def primary(data, board, cap, rule):
    return tuple(data.case(board, e, cap, rule) for e in board.matched)


def deltas(base, scenario):
    """Counts within one fixed cohort and one perturbation, not pooled over seeds/tasks."""
    out = Counter()
    for before, after in zip(base, scenario, strict=True):
        if before.status == "unresolved" or after.status == "unresolved":
            raise ValueError("unresolved case cannot be counted as a change")
        out["changed"] += before.k != after.k
        out["gain"] += before.k is None and after.k is not None
        out["loss"] += before.k is not None and after.k is None
        out["reach"] += after.k is not None
        out["zero"] += after.k == 0
    return out


def tex_table(spec, header, rows):
    return "\n".join([r"\begin{tabular}{@{}" + spec + "@{}}", r"\toprule", header + r" \\", r"\midrule",
                      *(row if row in (r"\midrule", r"\addlinespace") else row + r" \\" for row in rows),
                      r"\bottomrule", r"\end{tabular}", ""])


def block(name, n):
    return rf"\multicolumn{{{n}}}{{@{{}}l}}{{\textbf{{{name}}}}}"


def response_tex(data, b, basic, other):
    if b.key == "helm":
        scenarios = [("Whole-answer exact match", "attainable_em", other, None)]
    else:
        scenarios = [("All-Raw scores and caps", "all_raw", basic, None),
                     ("Raw-space cap, four eligible tests", "controlled_raw_4task", basic, "controlled_display_4task"),
                     ("Protected roster, first unflagged per name", "unique_fullname_unflagged_protected", other, None)]
    scenarios += [("Co-first success", "cofirst", basic, None),
                  (r"Coarser score precision ($10^{-4}$)", "precision_1e-4", basic, None)]
    rows = []
    for j, (title, sc, results, comparator) in enumerate(scenarios):
        if j:
            rows.append(r"\addlinespace")
        rows.append(block(title, 4))
        for c in CAPS:
            vals = []
            for r in RULES:
                base = (versions(results, comparator, c, r, b) if comparator is not None
                        else primary(data, b, c, r))
                d = deltas(base, versions(results, sc, c, r, b))
                vals.append(f'{d["changed"]} ({d["gain"]}/{d["loss"]})')
            rows.append(f"{c} & " + " & ".join(vals))
    return tex_table("rrrr", "Cap & Mean & Median & Borda", rows)


def unit_pairs_tex(b, partitions):
    header = (r"Cap & \shortstack{Mean\\fewer} & \shortstack{Equal\\breadth} & \shortstack{Median\\fewer} & "
              r"\shortstack{Mean\\only} & \shortstack{Median\\only} & Neither")
    rows = []
    for title, sc, results, caps in partitions:
        if rows:
            rows.append(r"\addlinespace")
        rows.append(block(title, 7))
        for c in caps:
            mean = versions(results, sc, c, "mean", b)
            median = versions(results, sc, c, "median", b)
            pair = Counter(pair_outcome(a, m) for a, m in zip(mean, median, strict=True))
            rows.append(" & ".join(map(str, [c, *[pair[k] for k in PAIR_FIELDS[:-1]]])))
    return tex_table("rrrrrrr", header, rows)


def headroom_tex(b, cases):
    rows = []
    for frac in FRACTIONS:
        vals = [sum(x.k is not None for x in versions(cases, "headroom_fraction", frac, r, b)) for r in RULES]
        rows.append(" & ".join(map(str, [frac, *vals])))
    return tex_table("rrrr", r"Headroom cap (\%) & Mean & Median & Borda", rows)


def range_cell(vals):
    lo, hi = min(vals), max(vals)
    return str(lo) if lo == hi else f"{lo}--{hi}"


def roster_tex(data, all_rows, caps):
    rows = []
    for b in data.boards:
        if rows:
            rows.append(r"\midrule")
        rows.append(block(f"{b.title} ($n={len(b.matched)}$)", 7))
        cases = all_rows[b.key]
        for cap in caps:
            for sc, retained in zip(ROSTERS, (25, 50, 75), strict=True):
                for r in ("mean", "median"):
                    for seed in SEEDS:
                        a = primary(data, b, cap, r)
                        if deltas(a, versions(cases, sc, cap, r, b, seed=seed))["changed"]:
                            raise ValueError(f"{b.key}: cardinal result not invariant to retained-leader roster")
                a = primary(data, b, cap, "borda")
                out = [deltas(a, versions(cases, sc, cap, "borda", b, seed=seed)) for seed in SEEDS]
                cells = [range_cell([d[k] for d in out]) for k in ("reach", "changed", "gain", "loss")]
                full = str(sum(case.k is not None for case in a))
                rows.append(" & ".join([str(cap), str(retained), full, *cells]))
    header = r"Cap & Kept (\%) & Full reach & Pruned reach & Changed $K$ & Reach gain & Reach loss"
    return tex_table("rrrrrrr", header, rows)


def omit_tex(data, b, cases):
    rows = []
    for cap in CAPS:
        for i, r in enumerate(RULES):
            a = primary(data, b, cap, r)
            out = [deltas(a, versions(cases, "omit", cap, r, b, omit=j)) for j in range(b.tasks)]
            cells = [range_cell([d[k] for d in out]) for k in ("reach", "changed", "gain", "loss", "zero")]
            rows.append(" & ".join([str(cap) if i == 0 else "", r.title(), *cells]))
    header = r"Cap & Rule & Reachable & Changed $K$ & Reach gain & Reach loss & Zero-task win"
    return tex_table("rlrrrrr", header, rows)


def percent(x):
    if 0 < x < 0.0005:
        return r"$<0.1$"
    if .9995 <= x < 1:
        return r"$>99.9$"
    return f"{100*x:.1f}"


def targeting_optimal_tex(source, data, ids):
    header = r"Cap & Rule & Finite $K$ & Random & \shortstack{Max. MC\\margin} & Headroom & One-step"
    out = []
    for b in data.boards:
        groups = defaultdict(dict)
        for row in read_csv(source / f"{b.key}_targeting.csv"):
            cap, rule, e, i = cap_points(row["cap_lattice"]), row["rule"], row["id"], int_num(row["index"])
            if not 0 <= i < len(ids[b.key]) or ids[b.key][i] != e or e not in b.matched or cap not in CAPS or rule not in RULES:
                raise ValueError(f"bad targeting identity or setting: {row}")
            case = data.case(b, e, cap, rule)
            k, wins, draws = [int_num(row[x]) for x in ("optimal_k", "successes", "draws")]
            if case.status != "optimal" or case.k != k or not 0 <= wins <= draws or draws <= 0 or e in groups[cap, rule]:
                raise ValueError(f"inconsistent conditional targeting case: {row}")
            p, a, c = (float(row[k]) for k in ("random_success", "ci_low", "ci_high"))
            exact = bool_num(row["exact"])
            arms = [int_num(row[name]) for name in ("headroom_success", "one_step_success")]
            if abs(wins/draws-p) > 1e-12 or not 0 <= a <= p+1e-12 <= c+2e-12 or c > 1+1e-12 or not set(arms) <= {0, 1}:
                raise ValueError(f"invalid targeting probabilities: {row}")
            if exact != (b.key == "openllm") or (not exact and draws != 10_000):
                raise ValueError(f"targeting precision/backend differs from the documented design: {row}")
            groups[cap, rule][e] = (p, max(p-a, c-p), *arms)
        if out:
            out.append(r"\midrule")
        out.append(block(f"{b.title} (matched $n={len(b.matched)}$)", 7))
        for cap in CAPS:
            for i, rule in enumerate(RULES):
                vals = groups[cap, rule]
                expected = {e for e in b.matched if data.case(b, e, cap, rule).status == "optimal"}
                if set(vals) != expected:
                    raise ValueError(f"{b.key}: incomplete finite-K targeting group {cap}/{rule}")
                if vals:
                    rand, mrgn, head, one = zip(*vals.values())
                    summary = [percent(fmean(rand)), f"{100*max(mrgn):.2f}" if b.key == "helm" else "---",
                               percent(fmean(head)), percent(fmean(one))]
                else:
                    summary = ["---"] * 4
                out.append(" & ".join([str(cap) if i == 0 else "", rule.title(), str(len(vals)), *summary]))
    return tex_table("rlrrrrr", header, out)


def render(source, out):
    from render_primary import sha256

    metadata = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
    data, ids, _, _ = read_primary(source, metadata)
    read_names = ["metadata.json"] + [f"{b.key}_{mode}.csv" for b in data.boards for mode in (
                  "cases", "paired", "entrants", "omit", "roster", "basic", "targeting", "em" if b.key == "helm" else "identity")]
    with TemporaryDirectory() as tmp:
        staged = Path(tmp)
        def save(name, table):
            (staged/name).write_text(table, encoding="utf-8")
        rosters = {}
        for b in data.boards:
            key = b.key
            basic = by_scenario(source, b, ids[key], "basic")
            other = by_scenario(source, b, ids[key], "em" if key == "helm" else "identity")
            omit = by_scenario(source, b, ids[key], "omit")
            rosters[key] = by_scenario(source, b, ids[key], "roster")
            save(f"responses-{key}.tex", response_tex(data, b, basic, other))
            save(f"headroom-{key}.tex", headroom_tex(b, basic))
            save(f"omissions-{key}.tex", omit_tex(data, b, omit))
            paired = [(r"Fraction of headroom (\%)", "headroom_fraction", basic, FRACTIONS)]
            if key == "helm":
                paired.append(("Whole-answer caps (points)", "attainable_em", other, CAPS))
            else:
                paired += [("All-Raw caps (points)", "all_raw", basic, CAPS),
                           ("Four eligible tests, display caps (points)", "controlled_display_4task", basic, CAPS),
                           ("Four eligible tests, raw caps (points)", "controlled_raw_4task", basic, CAPS)]
            save(f"response-pairs-{key}.tex", unit_pairs_tex(b, paired))
        save("roster-5.tex", roster_tex(data, rosters, (5,)))
        save("roster-all.tex", roster_tex(data, rosters, CAPS))
        save("targeting-at-optimum.tex", targeting_optimal_tex(source, data, ids))
        manifest = {"inputs": {k: sha256(source/k) for k in read_names},
                    "outputs": {f.name: sha256(f) for f in sorted(staged.iterdir())}}
        save("diagnostics-render.json", json.dumps(manifest, indent=2) + "\n")
        out.mkdir(parents=True, exist_ok=True)
        for f in staged.iterdir():
            (out/f.name).write_bytes(f.read_bytes())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("analysis_results", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    render(args.analysis_results, args.out)


if __name__ == "__main__":
    main()
