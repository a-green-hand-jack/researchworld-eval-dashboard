"""Render certified targeting, roster and sensitivity summaries without refitting."""

from __future__ import annotations

import csv
import json
from collections.abc import Iterable, Mapping
from pathlib import Path

from .evidence import RULE_NAMES, RULES
from .read_results import PRIMARY_CAP_POINTS
from .tables import _row, _write


BOARD_NAMES = {"helm": "HELM MMLU", "open_llm": "Open LLM"}
TARGETING_CAPS = {"helm": 10, "open_llm": 5}


def _csv(root: Path, key: str, filename: str) -> list[dict[str, str]]:
    path = root / key / f"{filename}.csv"
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if not rows or any(r["board"] != key for r in rows):
        raise ValueError(f"{path}: missing or incorrectly scoped diagnostic results")
    return rows


def _json(root: Path, key: str, filename: str) -> dict:
    data = json.loads((root / key / filename).with_suffix(".json").read_text(encoding="utf-8"))
    if data["board"] != key:
        raise ValueError(f"{key}/{filename}: incorrectly scoped diagnostic results")
    return data


def _group(title: str, ncols: int) -> str:
    return rf"\multicolumn{{{ncols}}}{{@{{}}l}}{{\textbf{{{title}}}}} \\"


def _table(path: Path, spec: str, labels: Iterable[str], body: list[str]) -> None:
    _write(path, [
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} " + spec + r" @{}}",
        r"\toprule", _row(*labels), r"\midrule", *body, r"\bottomrule", r"\end{tabular*}",
    ])


def _pct(value: float) -> str:
    # Keep a visibly positive estimate or bound when rounding alone would
    # turn it into a displayed zero.
    if 0 < value < 0.00005:
        return "$<0.005$"
    return f"{100 * value:.2f}"


def _random(row: dict[str, str], *, n: int, mcs: int, draws: int) -> str:
    if not 0 <= mcs <= n or int(row["draws_when_mc"]) != draws:
        raise ValueError("Targeting Monte Carlo denominator or seed audit disagrees with summary")
    p, lo, hi = (float(row[key]) for key in ("random_p", "random_ci_low", "random_ci_high"))
    if not 0 <= lo <= p <= hi <= 1:
        raise ValueError("Invalid random-support probability or Monte Carlo interval")
    if mcs == 0:
        if lo != p or hi != p:
            raise ValueError("Exact random-support value has a nondegenerate simulation interval")
        return _pct(p)
    return f"{_pct(p)} [{_pct(lo)}, {_pct(hi)}]"


def targeting_tables(root: Path, tables: Path, audit: Mapping[str, dict]) -> None:
    at_min, same_budget = [], []
    for key, name in BOARD_NAMES.items():
        cap = TARGETING_CAPS[key]
        m, cohort = len(audit[key]["tasks"]), audit[key]["matched_count"]
        proof = _json(root, key, "targeting_audit")
        if proof["cohort"] != cohort:
            raise ValueError(f"{key}: targeting and primary cohorts differ")
        draws = proof["draws"]
        k_values = (max(1, m // 4), m // 2)
        for buf, filename, all_k in (
            (at_min, "targeting_at_optimal", False), (same_budget, "targeting_by_budget", True),
        ):
            rows = [r for r in _csv(root, key, filename) if r["scenario"] == "additive_points" and int(r["cap"]) == cap]
            if all_k:
                rows = [r for r in rows if int(r["k"]) in k_values]
            count_k = len(k_values) if all_k else 1
            if len(rows) != len(RULES) * count_k:
                raise ValueError(f"{key}: incomplete targeting controls")
            if buf:
                buf.append(r"\addlinespace")
            buf.append(_group(f"{name}: {cap} points, {cohort} matched targets", 6))
            seen = set()
            for r in sorted(rows, key=lambda x: (int(x.get("k", 0)), RULES.index(x["rule"]))):
                n, mc = int(r["n"]), int(r["mc_cases"])
                k = r.get("k", "per target")
                identity = (k, r["rule"])
                if identity in seen or int(r["m"]) != m:
                    raise ValueError("Duplicate targeting row or mismatched task count")
                seen.add(identity)
                if all_k and n != cohort or not all_k and (int(r["of_matched"]) != cohort or not 0 < n <= cohort):
                    raise ValueError("Targeting denominator does not match declared scope")
                opt = int(r["optimal_successes"]) if all_k else n
                low, one = int(r["lowest_successes"]), int(r["one_step_successes"])
                if not 0 <= max(low, one) <= opt <= n or min(low, one) < 0:
                    raise ValueError("A targeting heuristic exceeds its scope or exact oracle")
                rand = _random(r, n=n, mcs=mc, draws=draws)
                buf.append(_row(RULE_NAMES[r["rule"]], k if all_k else n, f"{opt}/{n}", rand, f"{low}/{n}", f"{one}/{n}"))
    labels_right = ("Exact optimum", "Uniform (\\%)", "Lowest scores", "One-step")
    _table(tables / "targeting.tex", "l r r r r r", ("Rule", "Feasible", *labels_right), at_min)
    _table(tables / "targeting-budgets.tex", "l r r r r r", ("Rule", "Budget", *labels_right), same_budget)


def _range(row: dict[str, str], field: str) -> str:
    lo, hi = (int(row[f"{field}_{kind}"]) for kind in ("min", "max"))
    if not 0 <= lo <= hi <= int(row["n"]):
        raise ValueError(f"Out-of-range {field} diagnostic: {lo}--{hi}")
    return str(lo) if lo == hi else f"{lo}--{hi}"


def roster_table(root: Path, tables: Path, audit: Mapping[str, dict]) -> None:
    body = []
    for key, name in BOARD_NAMES.items():
        n = audit[key]["matched_count"]
        ranges = _csv(root, key, "prune_roster_ranges")
        scope = _csv(root, key, "roster_summary")
        if body:
            body.append(r"\addlinespace")
        body.append(_group(f"{name}: {n} matched targets", 8))
        for cap in (5, 10, 20):
            for fraction in (25, 50, 75):
                triplet = {r["rule"]: r for r in ranges if int(r["cap"]) == cap and int(r["retention"]) == fraction}
                if set(triplet) != set(RULES):
                    raise ValueError("Incomplete roster comparison")
                for r in triplet.values():
                    if int(r["n"]) != n or int(r["replicates"]) != 8:
                        raise ValueError("Unexpected roster cohort or number of seeded prunes")
                if any(_range(triplet[r], "changed") != "0" for r in ("mean", "median")):
                    raise ValueError("Cardinal K changed in a leader-retaining roster prune")
                sizes = {int(r["roster_n"]) for r in scope if int(r["cap"]) == cap and int(r["retention"]) == fraction}
                if len(sizes) != 1:
                    raise ValueError("Unexpected pruned opponent roster size")
                borda = triplet["borda"]
                body.append(_row(cap, fraction, f"{sizes.pop()-1:,}", *(_range(borda, field) for field in (
                    "changed", "gained_feasible", "lost_feasible", "cheaper_both_finite", "costlier_both_finite",
                ))))
    _table(tables / "roster-pruning.tex", "r r r r r r r r", (
        "Cap (pts)", "Keep (\\%)", "Opponents", "Changed", "Newly able", "Newly unable", "Fewer", "More",
    ), body)


def omitted_table(root: Path, tables: Path, audit: Mapping[str, dict]) -> None:
    body = []
    for key, name in BOARD_NAMES.items():
        n = audit[key]["matched_count"]
        m = len(audit[key]["tasks"])
        card_pairs = [r for r in _csv(root, key, "omit_task_paired_ranges") if (r["rule_a"], r["rule_b"]) == ("mean", "median")]
        if {int(r["cap"]) for r in card_pairs} != set(PRIMARY_CAP_POINTS) or len(card_pairs) != len(PRIMARY_CAP_POINTS):
            raise ValueError("Missing or duplicate task omission caps")
        if body:
            body.append(r"\addlinespace")
        body.append(_group(f"{name}: {m} omissions, {m-1} tasks per run, {n} matched targets", 7))
        for r in sorted(card_pairs, key=lambda row: int(row["cap"])):
            if (int(r["m"]), int(r["n"]), int(r["replicates"])) != (m-1, n, m):
                raise ValueError("Unexpected omitted-task or target denominator")
            body.append(_row(r["cap"], *(_range(r, field) for field in (
                "a_only", "b_only", "a_fewer", "b_fewer", "tie_finite", "tie_unreachable",
            ))))
    _table(tables / "task-omission.tex", "r rr rr rr", (
        "Cap (pts)", "Mean only", "Median only", "Mean fewer", "Median fewer", "Finite tie", "Neither",
    ), body)


def _triplets(rows: list[dict[str, str]], scenario: str, caps: Iterable[int], target_set: str, rules=RULES):
    for cap in caps:
        matched = [r for r in rows if (r["scenario"], int(r["cap"]), r["target_set"]) == (scenario, cap, target_set)]
        cells = {r["rule"]: r for r in matched}
        if len(matched) != len(rules) or set(cells) != set(rules):
            raise ValueError(f"Incomplete diagnostics for {scenario} at {cap} ({target_set})")
        nset = {int(r["n"]) for r in matched}
        roster = {int(r["roster_n"]) for r in matched}
        if len(nset) != 1 or len(roster) != 1:
            raise ValueError(f"Inconsistent denominators for {scenario} at {cap}")
        n, opponents = nset.pop(), roster.pop()-1
        for r in matched:
            counts = [int(r[field]) for field in ("gained_feasible", "lost_feasible", "cheaper_both_finite",
                                                  "costlier_both_finite", "equal_finite", "joint_failure")]
            compared = int(r["compared"])
            if not 0 <= int(r["zero"]) <= int(r["feasible"]) <= n <= opponents+1 or min(counts) < 0:
                raise ValueError("Sensitivity count outside declared denominator")
            if compared not in (0, n) or compared != sum(counts) or (compared == 0) != (r["reference"] == "none"):
                raise ValueError("Sensitivity pairs do not partition their reference cohort")
        yield cap, n, opponents, [cells[r] for r in rules]


def _values(rows: list[dict[str, str]], kind: str) -> str:
    if kind == "changed":
        if all(r["reference"] == "none" for r in rows):
            return "--"
        return "/".join(str(sum(int(r[k]) for k in (
            "gained_feasible", "lost_feasible", "cheaper_both_finite", "costlier_both_finite",
        ))) for r in rows)
    return "/".join(r[kind] for r in rows)


def scenarios_tables(root: Path, tables: Path) -> None:
    scenarios = {
        "helm": (("Whole answers", "whole_answer", (2, 5, 10)),),
        "open_llm": (("All Raw", "all_raw", PRIMARY_CAP_POINTS),
                     ("Four display caps", "four_display_units", (2, 5, 10)),
                     ("Four mapped Raw caps", "four_raw_units_mapped", (2, 5, 10))),
    }
    responses, conventions, identity = [], [], []
    for key, name in BOARD_NAMES.items():
        for body in (responses, conventions):
            if body:
                body.append(r"\addlinespace")
            body.append(_group(name, 6))
        source = _csv(root, key, "responses_summary")
        for label, scenario, caps in (*scenarios[key], ("Headroom fraction", "headroom_percent", (5,10,20,35,50,75))):
            unit = r"\%" if scenario == "headroom_percent" else " pts"
            for cap, n, _, values in _triplets(source, scenario, caps, "matched"):
                cap_text = f"{cap} pt" if unit == " pts" and cap == 1 else f"{cap}{unit}"
                responses.append(_row(label, cap_text, n, *(_values(values, field) for field in ("feasible", "changed", "zero"))))
        source = _csv(root, key, "conventions_summary")
        for label, scenario in (("Co-first", "cofirst"), (r"$10^6$ ticks/unit", "precision_1e6"), (r"$10^{12}$ ticks/unit", "precision_1e12")):
            for cap, n, _, values in _triplets(source, scenario, (0, 5, 10, 20), "matched"):
                conventions.append(_row(label, cap, n, *(_values(values, field) for field in ("feasible", "changed", "zero"))))
        if key == "open_llm":
            for label, scenario in (("Drop flagged", "drop_flagged"), ("One per name", "one_per_fullname"), ("One per vector", "one_per_display_vector")):
                for scope in ("Retained", "Reselected"):
                    values = _triplets(_csv(root, key, "design_summary"), scenario, (5, 10, 20), "matched_" + scope.lower())
                    for cap, n, opponents, rs in values:
                        identity.append(_row(label, scope, cap, n, f"{opponents:,}", _values(rs, "feasible"), _values(rs, "changed")))
    _table(tables / "response-scales.tex", "l r r r r r", ("Response", "Cap", "Targets", "Reachable", "Changed", "Zero"), responses)
    _table(tables / "conventions.tex", "l r r r r r", ("Convention", "Cap (pts)", "Targets", "Reachable", "Changed", "Zero"), conventions)
    _table(tables / "identity.tex", "l l r r r r r", ("Archive rule", "Cohort", "Cap (pts)", "Targets", "Opponents", "Reachable", "Changed"), identity)


def reversal_sensitivity_tables(root: Path, tables: Path, audit: Mapping[str, dict]) -> None:
    material, all_rows = [], []
    for key, name in BOARD_NAMES.items():
        material.extend([r"\addlinespace", _group(name, 6)] if material else [_group(name, 6)])
        all_rows.extend([r"\addlinespace", _group(name, 6)] if all_rows else [_group(name, 6)])
        primary = {"n": audit[key]["matched_count"], "domains": audit[key]["inverse_counts"]}
        design = _json(root, key, "design_audit")["inverse_counts"]
        conv = _json(root, key, "conventions_audit")["inverse_counts"]
        response = _json(root, key, "responses_audit")["inverse_counts"]

        def line(label, summary):
            values = []
            n = summary["n"]
            for domain in ("0_20", "0_100"):
                record = summary["domains"][domain]
                both, finite = record["reversal"], record["both_finite_reversal"]
                if not 0 <= finite <= both <= n:
                    raise ValueError("Invalid sensitivity reversal nesting")
                values.extend((finite, both - finite))
            return _row(label, n, *values)

        for row in (line("Primary", primary), line("Single original mean leader", design["fixed_mean_champion"])):
            material.append(row)
            all_rows.append(row)
        if "all_raw" in response:
            row = line("All Raw", response["all_raw"])
            material.append(row)
            all_rows.append(row)
        for tick in (6, 12):
            all_rows.append(line(rf"$10^{{{tick}}}$ ticks/unit", conv[f"precision_1e{tick}"]))
        if key == "open_llm":
            for case, label in (("fullname", "name"), ("display_vector", "score vector")):
                for scope in ("retained", "reselected"):
                    all_rows.append(line(f"One per {label} ({scope})", design[f"one_per_{case}_{scope}"]))
    for body, filename in ((material, "sensitivities.tex"), (all_rows, "inverse-sensitivities.tex")):
        _write(tables / filename, [
            r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l r rr rr @{}}", r"\toprule",
            _row("", "", r"\multicolumn{2}{c}{0--20 points}", r"\multicolumn{2}{c}{0--100 points}"),
            r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}",
            _row("Setting", "Targets", "Finite", "Extended-only", "Finite", "Extended-only"),
            r"\midrule", *body, r"\bottomrule", r"\end{tabular*}",
        ])


def median_control(root: Path, tables: Path, audit: Mapping[str, dict]) -> None:
    key = "open_llm"
    src = _csv(root, key, "conventions_summary")
    overview = [r for r in _csv(root, key, "curves") if r["stratum"] == "matched" and int(r["k"]) == int(r["m"])]
    main = {(int(r["cap"]), r["rule"]): int(r["reachable"]) for r in overview}
    body = []
    for cap, n, _, (mean, upper) in _triplets(src, "upper_median", PRIMARY_CAP_POINTS, "matched", rules=("mean", "upper_median")):
        if n != audit[key]["matched_count"] or int(mean["feasible"]) != main[cap, "mean"]:
            raise ValueError("Upper-median control changed a cardinal control or target denominator")
        body.append(_row(cap, mean["feasible"], main[cap,"median"], upper["feasible"], upper["zero"], _values([upper], "changed")))
    _table(tables / "median-control.tex", "r r r r r r", (
        "Cap (pts)", "Mean", "Conventional", "Upper", "Upper zero", "Upper changed",
    ), body)


def write(root: Path, tables: Path, audit: Mapping[str, dict]) -> None:
    targeting_tables(root, tables, audit)
    roster_table(root, tables, audit)
    omitted_table(root, tables, audit)
    scenarios_tables(root, tables)
    reversal_sensitivity_tables(root, tables, audit)
    median_control(root, tables, audit)
