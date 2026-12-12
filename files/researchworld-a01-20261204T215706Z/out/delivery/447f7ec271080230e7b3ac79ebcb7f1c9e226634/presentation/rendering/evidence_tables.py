"""Publication tabulars from analysis summaries; none changes the estimands."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from paired_table import tex_escape
from reachability import RULES
from study import Board, GRID_CAPS, Results, solver_budget
from witnesses import EXAMPLES


def tabular(spec: str, headers: Sequence[str], rows: Iterable[Sequence[str] | str]) -> str:
    def line(items: Sequence[str]) -> str:
        if len(items) != len(headers):
            raise ValueError(f"row/header width mismatch: {items!r}")
        return " & ".join(items) + " " + r"\\"
    return "\n".join([
        "% Generated tabular; requires booktabs. Include at 9 TeX pt or larger, unscaled.",
        rf"\begin{{tabular}}{{@{{}}{spec}@{{}}}}", r"\toprule", line(headers), r"\midrule",
        *(row if isinstance(row, str) else line(row) for row in rows),
        r"\bottomrule", r"\end{tabular}", "",
    ])


def section(title: str, n: int) -> str:
    return rf"\addlinespace[2pt]\multicolumn{{{n}}}{{@{{}}l}}{{\textbf{{{tex_escape(title)}}}}} \\"


def science(value: float) -> str:
    mantissa, exponent = f"{value:.2e}".split("e")
    return rf"${mantissa}\times 10^{{{int(exponent)}}}$" if value else "$0$"


def populations(boards: Sequence[Board]) -> str:
    helm, hf = boards
    if (helm.key, hf.key) != ("helm", "open"):
        raise ValueError("expected HELM then Open")
    source = [b.doc["source"] for b in boards]
    verified = [science(b["row_mean_max_abs_error_0_1"]) for b in source]
    labels = [b.label for b in boards]
    snap = [tex_escape(b['version'] if i == 0 else b['version'][:12])
            + f" ({b['snapshot_date']})" for i, b in enumerate(source)]
    leaders = [" / ".join(str(len(b.doc["ranks"][r]["leaders"]))
                           + (" (tied)" if b.doc["ranks"][r]["tied_first"] else "")
                           for r in RULES) for b in boards]
    matched = [str(len(b.doc["matched"])) for b in boards]
    return tabular("lll", ["", *[rf"\textbf{{{label}}}" for label in labels]], [
        ["Snapshot", *snap],
        ["Task units", f"{helm.m} subject exact-match scores", f"{hf.m} displayed components"],
        ["Entrant identity", "Run specification", "Submitted evaluation"],
        ["Full roster", *[f"{b.doc['entrants']:,}" for b in boards]],
        ["Matched competitive entrants", *matched],
        ["Baseline rank 1: mean / median / Borda", *leaders],
        ["Max. source-mean discrepancy on $[0,1]$", *verified],
    ])


def targeting(results: Results, boards: Sequence[Board], *, k_by_board=None) -> str:
    rows = []
    # Fixed-budget illustrations; comprehensive fixed-budget curves supplement this.
    k_by_board = {"helm": 15, "open": 2} if k_by_board is None else k_by_board
    for b in boards:
        doc = results.json(f"targeting/{b.key}-targeting-summary.json")
        n, k, cap = len(doc["matched"]), k_by_board[b.key], 5
        if doc["matched"] != b.doc["matched"]:
            raise ValueError("targeting uses a different matched cohort")
        rows.append(section(f"{b.label} (n = {n}; budget = {k} of {b.m} task units)", 5))
        for rule in RULES:
            p = doc["caps"][str(cap)][rule]
            if p["n"] != n or p["optimum_reach_count"][k] != b.panel(cap).curve(rule).reach[k]:
                raise ValueError("targeting optimum disagrees with primary budgets")
            rate = f"{100*p['mean_random_rate'][k]:.2f}"
            mc = p["mean_random_rate_uncertainty"]
            if mc is not None:
                lo = 100 * mc["pointwise_hoeffding95_lo"][k]
                hi = 100 * mc["pointwise_hoeffding95_hi"][k]
                rate += f" [{lo:.2f}, {hi:.2f}]"
            rows.append([rule.capitalize(), str(p["optimum_reach_count"][k]), rate,
                         str(p["heuristic_reach_count"]["one_step"][k]),
                         str(p["heuristic_reach_count"]["lowest_score"][k])])
    return tabular("lrrrr", ["Rule", "Oracle count", r"Uniform support (\%)",
                            "One-step count", "Lowest-score count"], rows)


def strata(boards: Sequence[Board]) -> str:
    groups = {
        "all": "Full roster", "native_challengers": "Native-mean rank 2--20",
        "mean_rank_1": "Native-mean rank 1", "mean_rank_2_5": "Native-mean rank 2--5",
        "mean_rank_6_20": "Native-mean rank 6--20", "mean_rank_21_100": "Native-mean rank 21--100",
        "mean_rank_101_500": "Native-mean rank 101--500", "mean_rank_501_plus": "Native-mean rank 501+",
    }
    rows = []
    for b in boards:
        rows.append(section(b.label, 2 + len(GRID_CAPS)))
        for group, label in groups.items():
            n = len(b.groups[group])
            if n:
                cells = []
                for cap in GRID_CAPS:
                    p = b.panel(cap, group)
                    cells.append("/".join(str(p.curve(r).reach[-1]) for r in RULES))
                rows.append([label, f"{n:,}", *cells])
    return tabular("lrrrrrr", ["Target group", "$n$", *[f"{p} pt" for p in GRID_CAPS]], rows)


def reversal_modes(boards: Sequence[Board]) -> str:
    rows = []
    for b in boards:
        rows.append(section(f"{b.label} (n = {len(b.doc['matched'])})", 7))
        for label, counts in zip(("0--20", "0--100"), b.comparison().summaries(), strict=True):
            rows.append([label, *[str(counts[k]) for k in [
                "mean_advantage_only", "median_advantage_only", "no_strict_ordering",
                "reversal_finite", "reversal_needs_unreachability", "unresolved"]]])
    return tabular("lrrrrrr", ["Cap range (pt)", "Mean only", "Median only", "No direction",
                              "Finite flip", "One-sided flip", "Unresolved"], rows)


def witness_cases(boards: Sequence[Board]) -> str:
    rows = []
    for b in boards:
        index, *tags = EXAMPLES[b.key]
        record = b.frontiers[index]
        for tag in sorted(tags, key=lambda t: record["main"][t]["cap_points"]):
            w = record["main"][tag]
            value = b.cap_at(w["cap"])
            lo, hi = next((b.cap_at(lo), min(20, b.cap_at(hi)))
                          for lo, hi, kind, _, _ in record["intervals"]
                          if kind == tag and b.cap_at(lo) < value <= min(20, b.cap_at(hi)))
            kk = [str(w[r]["k"]) if w[r]["k"] is not None else r"$\infty$"
                  for r in ("mean", "median")]
            rows.append([b.label, f"{float(value):.4f}", f"({float(lo):.4f}, {float(hi):.4f}]", *kk])
    return tabular("llrrr", ["Board", "Witness cap (pt)", "Constant-budget interval (pt)",
                            "$K_{\\rm mean}$", "$K_{\\rm median}$"], rows)


def _sensitivity_rules(scenario: str) -> tuple[str, ...]:
    return ("mean", "upper_median", "borda") if scenario == "upper_median" else RULES


def _expected_cap_units(scenario: str) -> str:
    return {
        "all_raw": "raw points",
        "headroom_fraction": "percent of remaining headroom",
        "whole_em_answers": "display points, whole answer gains only",
        "four_task_display_response": "display points on eligible tasks",
        "four_task_raw_response": "raw points on eligible tasks, mapped to display",
    }.get(scenario, "display points")


def _check_sensitivity_records(results, board, designs, displayed):
    """Assert that selected column identities/counts are reproducible per case."""
    seen = {cell: set() for cell in displayed}
    accumulated = {cell: [0, 0, 0] for cell in displayed}
    for case in results.jsonl(f"{board.key}-sensitivity/{board.key}-sensitivity-cases.jsonl.gz"):
        scenario, cap = case["scenario"], str(case["cap"])
        cell = (scenario, cap)
        if cell not in seen:
            continue
        p = case["target"]
        design = designs[scenario]
        if case["board"] != board.key or p not in design["target_indices"] or p in seen[cell]:
            raise ValueError(f"unexpected sensitivity case: {board.key}/{scenario}/{cap}/{p}")
        seen[cell].add(p)
        for i, rule in enumerate(_sensitivity_rules(scenario)):
            b = solver_budget(case["rules"][rule])
            b.validate(len(design["task_indices"]))
            if b.status == "unresolved":
                raise ValueError(f"cannot render exact counts from unresolved sensitivity: {cell}")
            accumulated[cell][i] += b.status == "finite"
    for (scenario, cap), expected in displayed.items():
        cell = (scenario, cap)
        if seen[cell] != set(designs[scenario]["target_indices"]) or accumulated[cell] != expected:
            raise ValueError(f"sensitivity summary/case mismatch: {board.key}/{scenario}/{cap}")


def scope(results: Results, boards: Sequence[Board], *, full: bool = False,
          secondary: bool = False) -> str:
    rows = []
    for b in boards:
        designs = results.json(f"{b.key}-sensitivity/{b.key}-sensitivity-summary.json")["designs"]
        n = len(b.doc["matched"])
        rows.append(section(f"{b.label} (n = {n})", 5))
        selected = {"reference_matched": "Primary display", "whole_em_answers": "Whole correct answers",
                    "all_raw": "All Raw scores + Raw cap",
                    "four_task_display_response": "Four eligible: display cap",
                    "four_task_raw_response": "Four eligible: Raw cap mapped to display",
                    "upper_median": "Fourth score in place of median"}
        if full and not secondary:
            selected["headroom_fraction"] = "Percent of headroom"
        if secondary:
            selected = {"co_first": "Co-first",
                        "lattice_10000000000": "Precision: $10^{-10}$ lattice",
                        "lattice_10000000000000": "Precision: $10^{-13}$ lattice",
                        "exclude_flagged": "Flagged rows excluded",
                        "fullname_fixed_names": "Canonicalized, matched names",
                        "fullname_recomputed_cohort": "Canonicalized, cohort recomputed"}
        displayed = {}
        for key, label in selected.items():
            if key not in designs or (key == "upper_median" and not full):
                continue
            settings = designs[key]["settings"]
            if settings["caps"] != _expected_cap_units(key):
                raise ValueError(f"unexpected cap units in {b.key}/{key}")
            if key.startswith("four_task_") and (settings["eligible_task_indices"] !=
                    b.doc["source"]["eligible_task_indices"] or designs[key]["task_indices"] != list(range(b.m))):
                raise ValueError(f"changed eligible or aggregated tasks in {b.key}/{key}")
            caps = ([k for k in designs[key]["group"] if (key == "headroom_fraction" or int(k) in GRID_CAPS)]
                    if full else ["5"])
            for i, cap in enumerate(caps):
                got = designs[key]["group"][cap]
                if got["n_targets"] != n:
                    raise ValueError(f"unexpected cohort size in {b.key}/{key}; label distinct denominator")
                vals = [got["reach_count"][r][-1] for r in _sensitivity_rules(key)]
                displayed[key, cap] = vals
                rows.append([label if not i else "", cap + (r"\%" if key == "headroom_fraction" else " pt"),
                             *map(str, vals)])
        _check_sensitivity_records(results, b, designs, displayed)
    median_heading = "Median or control" if full and not secondary and any(b.key == "open" for b in boards) else "Median"
    return tabular("llrrr", ["Scenario", "Cap", "Mean", median_heading, "Borda"], rows)


def borda_bounds(results: Results, boards: Sequence[Board]) -> str:
    rows = []
    for b in boards:
        doc = results.json(f"targeting/{b.key}-targeting-summary.json")
        rows.append(section(f"{b.label} (n = {len(doc['matched'])})", 6))
        for cap in GRID_CAPS:
            item = doc["caps"][str(cap)]["borda"]
            bnds = item["borda_bounds"]
            rows.append([str(cap), str(item["n_feasible"]), str(bnds["lower_equal"]),
                         str(bnds["static_equal"]), str(bnds["static_strict"]),
                         str(bnds["static_no_bound"])])
    return tabular("rrrrrr", ["Cap (pt)", "Feasible", "Lower = exact", "Static = exact",
                             "Static looser", "No static bound"], rows)


def integer_range(cell: dict) -> str:
    lo, hi = cell["minimum"], cell["maximum"]
    if int(lo) != lo or int(hi) != hi:
        raise ValueError("expected integer count range")
    return str(int(lo)) if lo == hi else f"{int(lo)}--{int(hi)}"


def perturbation(results: Results, boards: Sequence[Board], mode: str) -> str:
    rows = []
    for b in boards:
        doc = results.json(f"{b.key}-sensitivity/{b.key}-perturbation-summary.json")[mode]
        rows.append(section(f"{b.label} (n = {len(b.doc['matched'])})", 6))
        for cap in GRID_CAPS:
            cases = doc[str(cap)] if mode == "roster" else {f"{b.m} omissions": doc[str(cap)]}
            for i, (design, cell) in enumerate(cases.items()):
                label = design + r"\%" if mode == "roster" else design
                n_flip = cell["pairs"]["mean__median"]["targets_with_strict_order_flip"]
                reach = [integer_range(cell["rules"][r]["reach_count"]) for r in RULES]
                rows.append([str(cap) if not i else "", label, *reach, str(n_flip)])
    return tabular("rlrrrr", ["Cap (pt)", "Background retained" if mode == "roster" else "Perturbations",
                              "Mean", "Median", "Borda", "Mean/median flips"], rows)
