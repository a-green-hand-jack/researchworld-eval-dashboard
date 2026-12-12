"""Render C1 from the checked primary census (no score optimization here)."""

import argparse
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
from statistics import median

from budget_table import AnchorPanel, anchor_keys, write_budget_anchors
from paired_display import CutCounts, PanelCounts, plot_paired

PANELS = {"helm": "HELM MMLU", "hf": "Open LLM v2"}
COHORTS = {"full": "Full", "near_top": "Near-top"}
RULES = ("mean", "median")
ENDPOINTS = ("margin", "sole", "shared_or_better")
CAPS_PP = (2, 5, 10, 20)
CLASS_MAP = {
    "mean_only": "mean_advantage", "median_only": "median_advantage", "reversal": "reversal",
    "equal_nonempty": "equal", "both_empty": "both_empty", "unknown": "unknown",
}


def read_keys(path: Path) -> dict[str, dict]:
    rows = {}
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            if row["id"] in rows:
                raise ValueError(f"{path}: duplicate case key {row['id']!r}")
            rows[row["id"]] = row
    return rows


def cut_widths(m: int) -> tuple[int, ...]:
    return tuple(sorted({1, (m + 9) // 10, (m + 3) // 4, (m + 1) // 2, m}))


def cut_counts(sub: dict, widths: tuple[int, ...]) -> dict[tuple[int, int, str], CutCounts]:
    output = {}
    for row in sub["grid"]:
        cap = F(row["cap_exact"]) * 100
        if cap not in CAPS_PP or row["cap_pp"] != cap:
            raise ValueError("inconsistent absolute score pp cut")
        key = (row["k"], int(cap), row["endpoint"])
        if key in output or row["n"] != sub["n"]:
            raise ValueError(f"duplicate cut row or changed denominator at {key}")
        counts = CutCounts(**row["counts"])
        if any(type(n) is not int or n < 0 for n in vars(counts).values()) or sum(vars(counts).values()) != sub["n"]:
            raise ValueError(f"joint counts do not partition targets at {key}")
        output[key] = counts
    if output.keys() != {(k, c, end) for k in widths for c in CAPS_PP for end in ENDPOINTS}:
        raise ValueError("wrong cut grid")
    return output


def visible_directions(case: dict, widths: tuple[int, ...]) -> tuple[bool, bool]:
    """Use released decisions at the finite margin grid, not plotted floats."""
    cuts = {F(row["cap_exact"]) * 100: row["margin"] for row in case["cuts"]}
    if set(cuts) != set(CAPS_PP) or len(case["cuts"]) != len(CAPS_PP):
        raise ValueError(f"{case['id']}: wrong case-level cap grid")
    mean = med = False
    for cut in cuts.values():
        for k in widths:
            a, b = (cut[r]["min_k"] for r in RULES)
            a, b = (a is not None and a <= k), (b is not None and b <= k)
            mean |= a and not b
            med |= b and not a
    return mean, med


def rational_widths(cases, sub):
    """Summarize exact per-target interval widths; never classify a frontier."""
    directions = {}
    reversals = [row for row in cases if row["class"] == "reversal"]
    for side in RULES:
        recs = [row["directions"][side] for row in cases if row["directions"][side]["max_width_exact"] is not None]
        widths = [100 * F(row["max_width_exact"]) for row in recs]
        counts = {"n": len(recs), "thin_n": sum(r["thin"] for r in recs),
                  "has_singleton_n": sum(r["has_singleton"] for r in recs),
                  "singleton_only_n": sum(r["singleton_only"] for r in recs)}
        for key, value in counts.items():
            if value != sub["direction"][side][key]:
                raise ValueError(f"case widths disagree with summary at {side}/{key}")
        directions[side] = {
            **counts, "min_width_pp": str(min(widths)) if widths else None,
            "median_width_pp": str(median(widths)) if widths else None,
            "max_width_pp": str(max(widths)) if widths else None,
        }
    return directions, reversals


def reversal_stats(reversals, widths):
    # Width flag in absolute score pp, separate from exact class adjudication.
    # A zero is not an absent direction: singleton-only directions can reverse.
    present_at_grid = Counter()
    width_groups = Counter()
    by_direction = {side: [] for side in RULES}
    for row in reversals:
        n_wide = 0
        for side in RULES:
            width = 100 * F(row["directions"][side]["max_width_exact"])
            by_direction[side].append(width)
            n_wide += width > F(1, 10)
        width_groups[n_wide] += 1
        present_at_grid[visible_directions(row, widths)] += 1
    return {
        "n": len(reversals),
        "median_width_pp": {side: str(median(vals)) if vals else None for side, vals in by_direction.items()},
        "width_over_0_1pp": {"both": width_groups[2], "one": width_groups[1], "neither": width_groups[0]},
        "direction_seen_at_any_margin_cut": {
            "both": present_at_grid[True, True], "mean_only": present_at_grid[True, False],
            "median_only": present_at_grid[False, True], "neither": present_at_grid[False, False],
        },
    }


def load_panel(root: Path, panel: str):
    s_path = root / f"{panel}-summary.json"
    c_path = root / f"{panel}-cases.jsonl.gz"
    r_path = root / f"{panel}-roster.jsonl.gz"
    inputs = {}
    for path in (s_path, c_path, r_path):
        with path.open("rb") as stream:
            inputs[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    summary = json.loads(s_path.read_text(encoding="utf-8"))
    roster, cases = read_keys(r_path), read_keys(c_path)
    if summary["panel"] != panel or summary["pair_source"] != "all common nonleaders":
        raise ValueError(f"{panel}: expected the full common-nonleader census")
    if summary["cap_unit"] != "absolute task-score percentage points" or summary["margin_pp"] != 0.1:
        raise ValueError(f"{panel}: wrong cap axis or positive margin")
    if len(roster) != summary["eligible_n"] or len(cases) != summary["paired_n"]:
        raise ValueError(f"{panel}: wrong cohort sizes")
    if cases.keys() != {i for i, r in roster.items() if r["pair_target"]}:
        raise ValueError(f"{panel}: case keys are not the full roster's paired target keys")
    for i, row in cases.items():
        if row["status"] != "exact":
            raise ValueError(f"{panel}: presentation adapter was checked only for exact exported case decisions: {i}")
        if any(row[key] != roster[i][key] for key in ("near_top", "baseline_mean_rank", "panel")):
            raise ValueError(f"{panel}: case and roster disagree: {i}")
    m = summary["m"]
    widths = cut_widths(m)
    if list(widths) != summary["cut_widths"] or list(CAPS_PP) != summary["cut_caps_pp"] or len(summary["tasks"]) != m:
        raise ValueError(f"{panel}: wrong task count or prespecified cut grid")
    if len(summary["subsets"]) != len(COHORTS):
        raise ValueError(f"{panel}: unexpected cohort records")
    subsets = {r["cohort"]: r for r in summary["subsets"]}
    if subsets.keys() != COHORTS.keys():
        raise ValueError(f"{panel}: wrong cohorts")
    flow = summary["data_flow"]
    if flow["eligible_keys"] != len(roster) or not 0 <= summary["native_replayed_n"] <= len(roster):
        raise ValueError(f"{panel}: eligibility or replay count inconsistent with roster")
    vals = {"label": PANELS[panel], "n_eligible": len(roster), "m": m, "input_sha256": inputs,
            "margin_aggregate_pp": summary["margin_pp"], "k_cuts": widths, "c_cuts_pp": CAPS_PP,
            "near_top_rank_cutoff": summary["near_top_rank_cutoff"], "cohorts": {},
            "provenance": {"source_keys": flow["distinct_source_keys"], "excluded": len(summary["excluded"]),
                           "eligible_model_names": flow["eligible_distinct_model_names"],
                           "eligible_unavailable": flow.get("eligible_unavailable_keys"),
                           "native_replayed_n": summary["native_replayed_n"],
                           "max_native_replay_error_pp": summary["max_native_replay_error_pp"],
                           "exhaustive_median_case_n": summary["validation"]["exhaustive_median_case_n"]}}
    grid = {}
    for cohort in COHORTS:
        sub = subsets[cohort]
        chosen = [r for r in cases.values() if cohort == "full" or r["near_top"]]
        if len(chosen) != sub["n"] or (cohort == "near_top" and len(chosen) != summary["near_top_n"]):
            raise ValueError(f"{panel}: wrong subset denominator, {cohort}")
        categories = Counter(r["class"] for r in chosen)
        if set(sub["categories"]) != set(CLASS_MAP) or any(categories[c] != n for c, n in sub["categories"].items()):
            raise ValueError(f"{panel}: case classes disagree with summary, {cohort}")
        grid[cohort] = cut_counts(sub, widths)
        dirs, revs = rational_widths(chosen, sub)
        vals["cohorts"][cohort] = {"n": sub["n"], "categories": sub["categories"], "by_direction": dirs,
                                    "reversals": reversal_stats(revs, widths),
                                    "global_empty": sub["global_empty"], "global_ceiling_equal": sub["global_ceiling_equal"]}
    full, top = (vals["cohorts"][x] for x in COHORTS)
    panel_counts = PanelCounts(
        f"{PANELS[panel]} ({m} tasks)", widths, CAPS_PP,
        {(k, c): n for (k, c, end), n in grid["near_top"].items() if end == "margin"},
        len(roster), full["n"], top["n"],
        *[{CLASS_MAP[key]: n for key, n in sub["categories"].items()} for sub in (full, top)],
    )
    anchors = AnchorPanel(
        PANELS[panel], len(roster), m, full["n"], top["n"],
        *[{(k, c): (grid[cohort][k, c, "margin"], grid[cohort][k, c, "sole"]) for k, c in anchor_keys(m)}
          for cohort in COHORTS],
    )
    return panel_counts, anchors, vals


def pp(raw: str | None) -> str:
    """Round nonnegative exact pp half up to 2 dp; keep true zero distinct."""
    if raw is None:
        return "--"
    f = F(raw)
    hundredths = (f.numerator * 200 + f.denominator) // (2 * f.denominator)
    if f and hundredths == 0:
        return r"$<0.01$"
    return f"{hundredths // 100}.{hundredths % 100:02d}"


def tables(values, output):
    row_end = r" \\"
    # Absolute widths among reversals, same denominator for both directions.
    rows = [r"% Requires booktabs; center without resizing.", r"\begingroup\small\setlength{\tabcolsep}{3pt}",
            r"\begin{tabular}{@{}lrrrrrrr@{}}", r"\toprule",
            r"& & \multicolumn{2}{c}{Median width (pp)} & \multicolumn{3}{c}{Directions wider than 0.1 pp} & " + row_end,
            r"\cmidrule(lr){3-4}\cmidrule(lr){5-7}",
            r"Cohort & Reversals & Mean & Median & Both & One & None & Both on grid" + row_end]
    all_rows = [r"% Requires booktabs; center without resizing.", r"\begingroup\small\setlength{\tabcolsep}{3pt}",
                r"\begin{tabular}{@{}llrrrrrr@{}}", r"\toprule",
                r"Cohort & Direction & Cases & Min. & Median & Max. & Thin & Singleton only" + row_end]
    for panel in values.values():
        for lines in (rows, all_rows):
            lines.extend((r"\midrule", rf"\multicolumn{{8}}{{@{{}}l}}{{\textbf{{{panel['label']}}}}}" + row_end))
        for code, label in COHORTS.items():
            record = panel["cohorts"][code]
            rev = record["reversals"]
            row = [label, f"{rev['n']:,}", *[pp(rev["median_width_pp"][side]) for side in RULES],
                   *[f"{rev['width_over_0_1pp'][k]:,}" for k in ("both", "one", "neither")],
                   f"{rev['direction_seen_at_any_margin_cut']['both']:,}"]
            rows.append(" & ".join(row) + row_end)
            for side in RULES:
                d = record["by_direction"][side]
                other = [label, f"{side.capitalize()} only", f"{d['n']:,}",
                         *[pp(d[k]) for k in ("min_width_pp", "median_width_pp", "max_width_pp")],
                         f"{d['thin_n']:,}", f"{d['singleton_only_n']:,}"]
                all_rows.append(" & ".join(other) + row_end)
    for rows, name in ((rows, "reversal-widths"), (all_rows, "directional-widths")):
        rows.extend((r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""))
        (output / f"{name}.tex").write_text("\n".join(rows), encoding="utf-8")


def sci_pp(number):
    value = Decimal(str(number))
    if not value.is_finite() or value < 0:
        raise ValueError("expected a finite nonnegative replay error")
    if not value:
        return "0"
    scale = value.adjusted()
    rounded = value.scaleb(-scale).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if rounded == 10:
        rounded, scale = Decimal("1.00"), scale + 1
    return rf"${rounded}\times 10^{{{scale}}}$"


def provenance_table(values, output: Path) -> None:
    counts = lambda n: f"{n:,}" if n is not None else "--"
    cols = {k: {"tasks": v["m"], "eligible": v["n_eligible"], "paired": v["cohorts"]["full"]["n"],
                "near": v["cohorts"]["near_top"]["n"], **v["provenance"]} for k, v in values.items()}
    specs = (
        ("tasks", "Scored tasks", counts),
        ("source_keys", "Distinct source configuration keys", counts),
        ("excluded", "Primary exclusions recorded", counts),
        ("eligible", "Eligible configurations (rival field)", counts),
        ("eligible_model_names", "Distinct model names in eligible field", counts),
        ("eligible_unavailable", "Eligible, not marked available on Hub", counts),
        ("paired", "Paired nonleader configurations", counts),
        ("near", "Paired nonleaders in frozen near-top", counts),
        ("native_replayed_n", "Configurations with native score replay", counts),
        ("max_native_replay_error_pp", "Maximum absolute native replay error (pp)", sci_pp),
        ("exhaustive_median_case_n", "Cases with all-subset median cross-check", lambda n: counts(n or None)),
    )
    row_end = r" \\"
    rows = [r"% Requires booktabs. Center at natural size.", r"\begingroup\small",
            r"\begin{tabular}{@{}lrr@{}}", r"\toprule",
            " & " + " & ".join(PANELS[k] for k in cols) + row_end, r"\midrule"]
    for key, heading, fmt in specs:
        rows.append(" & ".join([heading, *[fmt(v[key]) for v in cols.values()]]) + row_end)
    rows.extend([r"\bottomrule", r"\end{tabular}%", r"\endgroup", ""])
    output.write_text("\n".join(rows), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analysis/results/primary"))
    parser.add_argument("--out", type=Path, default=Path("exhibits"))
    args = parser.parse_args()
    loaded = {panel: load_panel(args.results, panel) for panel in PANELS}
    vals = {k: v[2] for k, v in loaded.items()}
    plot_paired(tuple(v[0] for v in loaded.values()), args.out / "figures/frontiers.pdf")
    write_budget_anchors(tuple(v[1] for v in loaded.values()), args.out / "tables/budget-anchors.tex")
    tables(vals, args.out / "tables")
    provenance_table(vals, args.out / "tables/primary-provenance.tex")
    (args.out / "values").mkdir(parents=True, exist_ok=True)
    (args.out / "values/primary.json").write_text(json.dumps(vals, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
