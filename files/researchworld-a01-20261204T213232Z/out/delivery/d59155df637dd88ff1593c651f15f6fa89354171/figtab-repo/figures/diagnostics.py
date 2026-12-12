"""Generate claim-specific diagnostics from paired sensitivity and targeting outputs."""

from collections import Counter
from fractions import Fraction

from .breadth import RULES
from .latex import table_float
from .reachability import tex_escape


_STATES = ("becomes_reachable", "becomes_unreachable", "fewer_tasks", "more_tasks")


def tabular(headers, records, alignment=None):
    """Compact, native-size booktabs fragment; no scaling or tiny type."""
    ncol = len(headers)
    alignment = alignment or ("l" + "r" * (ncol - 1))
    env = "tabularx" if "X" in alignment else "tabular"
    linewidth = r"{\linewidth}" if env == "tabularx" else ""
    lines = [r"\begingroup\setlength{\tabcolsep}{4pt}",
             rf"\begin{{{env}}}{linewidth}{{@{{}}{alignment}@{{}}}}", r"\toprule"]
    for i, record in enumerate((headers, *records)):
        if len(record) != ncol:
            raise ValueError(f"Bad table row {record!r}")
        lines.append(" & ".join(tex_escape(str(c)) for c in record) + r" \\")
        if i == 0:
            lines.append(r"\midrule")
    lines += [r"\bottomrule", rf"\end{{{env}}}", r"\endgroup", ""]
    return "\n".join(lines)


def spread(vals):
    low, high = min(vals), max(vals)
    return str(low) if low == high else f"{low}--{high}"


def pct(p):
    p = float(p)
    if not 0 <= p <= 1:
        raise ValueError("Invalid success probability")
    if 0 < p < 0.0001:
        return format(100 * p, ".2g")
    if p == 0 or p == 1:
        return str(round(p * 100))
    return f"{p * 100:.2f}"


def targeting_table(scores, out, rows, write, names, *, fixed_budget=False, all_caps=False):
    rec = []
    windows = (1, 2, 5, 10, 20) if all_caps else (5,)
    for s in scores:
        data = list(rows(s.root / "targeting_summary.csv"))
        n_matched = len(s.groups["matched"])
        k_allowed = 10 if s.board == "helm" else 2
        per_cap = []
        for cap in windows:
            for r in RULES:
                pop = "matched" if fixed_budget else "per_target_minimum_among_reachable"
                (row,) = (x for x in data if int(x["cap"]) == cap and x["rule"] == r and x["population"] == pop
                          and (not fixed_budget or int(x["budget"]) == k_allowed))
                matched = s.matched_panel.reachability(r, Fraction(cap))
                if fixed_budget:
                    if int(row["n"]) != n_matched or abs(float(row["oracle"]) * n_matched - matched.certified[k_allowed]) > 1e-9:
                        raise ValueError("Fixed targeting budgets differ from certified reachability")
                elif int(row["n"]) != matched.certified[-1] or float(row["oracle"]) != 1.0:
                    raise ValueError("Targeting at the minimum must cover every reachable target once")
                mc = row["mc_ci_low"] != ""
                chance = pct(row["random_p"])
                if mc:
                    chance += f" [{pct(row['mc_ci_low'])}, {pct(row['mc_ci_high'])}]"
                per_cap.append((cap, r.title(), row["n"], pct(row["oracle"]), pct(row["lowest_score"]),
                                pct(row["one_step"]), chance))
        rec += [(names[s.board] if i == 0 else "", *row) for i, row in enumerate(per_cap)]
    headers = ("Board", "Cap", "Rule", "Targets", "Optimal", "Lowest", "One-step", "Random")
    tex = tabular(headers, rec, "lrlrrrrr")
    common = (r" All success rates are percentages, averaged over the named targets. Lowest sorts baseline scores "
              r"from low to high; one-step sorts the achieved one-task margin against the leading updated rival. "
              r"Random is uniform over supports of the indicated size; brackets are pointwise 95\% Hoeffding "
              r"Monte Carlo intervals for HELM mean/Borda, not sampling intervals for the benchmarks. "
              r"HELM median uses exact hypergeometric counts, and Open LLM exhausts all subsets.")
    if fixed_budget:
        stem = "targeting-fixed"
        caption = (r"Same-budget targeting at a five-point cap. All matched targets are included, at a "
                   r"fixed budget within each board (HELM: 10 tasks; Open LLM: 2 tasks)." + common)
    elif all_caps:
        stem = "targeting-grid"
        caption = (r"Targeting at each reachable entrant's optimal budget across additive caps. "
                   r"For each rule, the same target and its certified minimum breadth are used by every strategy. "
                   r"Targets unattainable even with all tasks are excluded." + common)
    else:
        stem = "targeting"
        caption = (r"At a five-point cap, selecting tasks matters even when enough tasks are available. "
                   r"The budget is each reachable target's certified minimum breadth under the given rule, held "
                   r"fixed across strategies; unreachable targets are excluded." + common)
    write(out / f"tables/{stem}.tex", table_float(tex, f"tab:{stem}", caption))
    return f"tables/{stem}.tex"


def borda_roster_table(scores, out, rows, read_json, write, names, *, all_caps=False):
    data = []
    windows = (2, 5, 10) if all_caps else (5,)
    for s in scores:
        roster = read_json(s.root / "sensitivity_settings.json")
        seeds = roster["roster_seeds"]
        perm = [r for r in rows(s.root / "sensitivity_deltas.csv.gz") if r["scenario"] == "roster"]
        for kcap, cap in enumerate(windows):
            for kr, retention in enumerate(roster["roster_background_retention_percent"]):
                select = [p for p in perm if p["variant"].split("%")[0] == str(retention) and int(p["cap"]) == cap]
                if {(p["variant"], p["rule"]) for p in select} != {
                    (f"{retention}%-{seed}", r) for seed in seeds for r in RULES
                } or len(select) != len(seeds) * len(RULES):
                    raise ValueError("Roster simulation did not cover all specified seeds/rules")
                if any(int(p["n"]) != len(s.groups["matched"]) or int(p["unresolved"]) != 0 for p in select):
                    raise ValueError("Roster case count/status mismatch")
                if any(any(int(p[f]) for f in _STATES) for p in select if p["rule"] != "borda"):
                    raise ValueError("Cardinal negative control did not stay invariant")
                x = [p for p in select if p["rule"] == "borda"]
                data.append((names[s.board] if kcap == kr == 0 else "", cap, f"{retention}%", x[0]["n"],
                             *(spread([int(p[k]) for p in x]) for k in _STATES)))
    stem = "borda-roster-grid" if all_caps else "borda-roster"
    tex = tabular(("Board", "Cap", "Kept", "Targets", "Can now win", "Cannot now win", "Fewer", "More"), data)
    caption = (
        r"Pruning background entrants changes Borda breadth and reachability without changing the "
        r"remaining scores. Caps are additive points per task. We retain all matched targets and baseline leaders "
        r"and vary only the indicated fraction of other entrants kept. Numbers are ranges of target counts "
        r"across ten seeded rosters at each retention rate, relative to the full roster. Fewer/more compare "
        r"finite breadth; win transitions compare reachability at the all-task budget. Mean and median "
        r"have no changes in any cell."
    )
    write(out / f"tables/{stem}.tex", table_float(tex, f"tab:{stem}", caption))
    return f"tables/{stem}.tex"


def borda_bound_table(scores, out, rows, write, names):
    records = []
    false_wins = []
    for s in scores:
        selected = set(s.groups["matched"])
        rec = {cap: Counter() for cap in (2, 5, 10)}
        failed, false = 0, 0
        for row in rows(s.root / "primary_cases.csv.gz"):
            if row["entrant"] not in selected or row["rule"] != "borda" or int(row["cap"]) not in rec:
                continue
            if row["status"] == "unreachable":
                failed += 1
                false += bool(row["incumbent_only"])
                continue
            if row["status"] != "optimal":
                raise ValueError(f"Noncertified Borda case in bound diagnostics: {row!r}")
            n = rec[int(row["cap"])]
            k, lo = int(row["k"]), int(row["single_rival_lower"])
            inc = int(row["incumbent_only"])
            up = int(row["no_displacement_upper"]) if row["no_displacement_upper"] else None
            if not (inc <= lo <= k and (up is None or up >= k)):
                raise ValueError(f"Borda bounds fail ordering consistency: {row!r}")
            n.update({"reach": 1, "inc_loose": inc < k, "lo_loose": lo < k, "up_loose": up is not None and up > k,
                      "up_inf": up is None})
        false_wins.append(f"{names[s.board]}: {false}/{failed}")
        records.extend((names[s.board] if i == 0 else "", cap, r["reach"], r["inc_loose"], r["lo_loose"],
                        r["up_loose"], r["up_inf"]) for i, (cap, r) in enumerate(rec.items()))
    caption = (
        r"Borda rival-bound diagnostics for matched entrants with finite exact breadth. "
        r"The incumbent shortcut clears only the original highest rival after its displacement. The lower "
        r"bound is the maximum of the single-rival optima; the upper bound clears the old highest rival "
        r"total without crediting any demotion. An unavailable upper bound is not exact infeasibility. "
        r"Across these caps, the incumbent shortcut predicts reachability on " + "; ".join(false_wins) +
        r" certified failures. Agreement in breadth does not verify any particular support."
    )
    tex = tabular(("Board", "Cap", "Finite", "Incumbent low", "Bound low", "Bound high", "No upper"), records)
    write(out / "tables/borda-bounds.tex", table_float(tex, "tab:borda-bounds", caption))
    return "tables/borda-bounds.tex"


def response_table(scores, out, rows, write, names):
    records = []
    for s in scores:
        modes = ({("whole_answer", "pinned_test_denominators"): "Whole answers"} if s.board == "helm" else
                 {("controlled_units", "four_raw_mapped_endpoints"): "Raw-mapped (four)",
                  ("scale", "all_raw"): "All Raw"})
        x = list(rows(s.root / "sensitivity_deltas.csv.gz"))
        for mode, label in modes.items():
            n_r = len(s.groups["matched"])
            for j, cap in enumerate((2, 5, 10)):
                for k, r in enumerate(RULES):
                    (p,) = (p for p in x if (p["scenario"], p["variant"]) == mode and int(p["cap"]) == cap
                            and p["rule"] == r)
                    if int(p["n"]) != n_r or int(p["unresolved"]) != 0:
                        raise ValueError("Response check must use the same matched targets")
                    records.append((label if j == k == 0 else "", cap if k == 0 else "", r.title(), *[p[f] for f in _STATES]))
    caption = (
        r"Response units change reachability as well as breadth. Whole answers on HELM (20 targets) "
        r"replace relaxed caps by integer correct-answer gains. Open LLM (36 targets) has two contrasts: "
        r"all Raw changes both scores and responses relative to the primary display setting; raw-mapped "
        r"compares raw- to display-point responses on IFEval, MATH Lvl 5, GPQA and MMLU-PRO, keeping "
        r"BBH/MUSR fixed and scoring all six tasks. Cap labels are points in each contrast's scale. "
        r"Entries count paired changes; fewer/more refer to the same target with finite breadth in both arms."
    )
    tex = tabular(("Response", "Cap", "Rule", "Can now win", "Cannot now win", "Fewer", "More"), records,
                  "lrlrrrr")
    write(out / "tables/response-units.tex", table_float(tex, "tab:response-units", caption))
    return "tables/response-units.tex"
