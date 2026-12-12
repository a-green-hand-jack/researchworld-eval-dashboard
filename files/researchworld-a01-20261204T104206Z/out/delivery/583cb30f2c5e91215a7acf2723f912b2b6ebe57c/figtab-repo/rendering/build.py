"""Regenerate the paper's presentation artifacts from certified analysis files."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from .diagnostics import write as write_diagnostics
from .evidence import RULES, paired, reachability
from .interval_widths import Pivotal, summarize
from .inverse import InverseBoard, render as render_inverse
from .ordinal import summarize as summarize_ordinal, table as ordinal_table
from .pdfcheck import check
from .reachability import BoardPanels, PlacedStyle, render as render_reachability
from .read_results import DOMAINS, MAIN_CAP_POINTS, PRIMARY_CAP_POINTS, Entrant, entrants, inverse, primary, select
from .tables import board_table, interval_table, paired_table, pivotal_table, scope_table, supplement_paired


BOARDS = {
    "helm": ("HELM MMLU", "subjects"),
    "open_llm": ("Open LLM", "components"),
}
# The NeurIPS 2026 5.5-inch single column is 396 bp = 397.485 TeX pt.
WIDTH_BP = 396.0
PLACED_TEX_PT = 5.5 * 72.27
MIN_TEX_PT = 8.0  # venue owner's placed readability target, not a formal venue rule
STYLE = PlacedStyle(WIDTH_BP, 9.0)
STRATA = (
    ("mean_rank_1", "Mean rank 1", 1, 1),
    ("mean_rank_2_5", "Mean ranks 2--5", 2, 5),
    ("mean_rank_6_20", "Mean ranks 6--20", 6, 20),
    ("mean_rank_21_100", "Mean ranks 21--100", 21, 100),
    ("mean_rank_101_plus", "Mean ranks 101+", 101, None),
)


@dataclass(frozen=True)
class BoardView:
    audit: dict
    scopes: dict[str, BoardPanels]
    inverse: InverseBoard
    intervals: dict
    pivotal: dict[str, Pivotal]


def _verify_summaries(result_dir: Path, board: str, scopes: dict[str, BoardPanels]) -> None:
    """Independently compare rendered count inputs against analysis CSV summaries."""
    curves_needed, paired_needed = {}, {}
    for scope, view in scopes.items():
        if scope == "mean_top":  # an intersection supplement, not an analysis CSV stratum
            continue
        for cap_label, panel in view.panels.items():
            cap = int(cap_label)
            info = (panel.size, panel.task_count)
            for rule in RULES:
                counts = reachability(panel, rule)
                for k, reached in enumerate(counts.reached):
                    curves_needed[(cap, scope, rule, k)] = (*info, reached)
            for a, b in combinations(RULES, 2):
                c = paired(panel, a, b)
                paired_needed[(cap, scope, a, b)] = (
                    *info, c.only_left, c.only_right, c.left_fewer_finite, c.right_fewer_finite, c.equal_finite, c.neither,
                )
    for kind, required, fields in (
        ("curves", curves_needed, ("n", "m", "reachable")),
        ("paired", paired_needed, ("n", "m", "a_only", "b_only", "a_fewer", "b_fewer", "tie_finite", "tie_unreachable")),
    ):
        path = result_dir / f"{kind}.csv"
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                entry = (row["rule"], int(row["k"])) if kind == "curves" else (row["rule_a"], row["rule_b"])
                key = (int(row["cap"]), row["stratum"], *entry)
                if row["board"] != board or required.pop(key, None) != tuple(int(row[k]) for k in fields):
                    raise ValueError(f"{path}: inconsistent, unexpected or duplicate summary at {key!r}")
        if required:
            raise ValueError(f"{path}: missing summary for {next(iter(required))!r}")


def _scope_ids(roster: dict[str, Entrant]) -> dict[str, tuple[str, ...]]:
    scopes: dict[str, tuple[str, ...]] = {
        "all": tuple(roster),
        "matched": tuple(e.id for e in roster.values() if e.matched),
        "mean_top": tuple(e.id for e in roster.values() if e.matched and e.ranks["mean"] <= 20),
    }
    for key, _, low, high in STRATA:
        ids = tuple(e.id for e in roster.values() if low <= e.ranks["mean"] and (high is None or e.ranks["mean"] <= high))
        if ids:
            scopes[key] = ids
    return scopes


def _load_board(root: Path, key: str) -> BoardView:
    name, unit = BOARDS[key]
    data = root / key
    audit = json.loads((data / "audit.json").read_text(encoding="utf-8"))
    if audit["board"] != key or audit["strict"] is not True:
        raise ValueError(f"{key}: expected primary strict-first evidence")
    tasks = audit["tasks"]
    if len(tasks) != len(set(tasks)) or audit["cap_ticks_per_point"] * 100 != audit["ticks_per_unit"]:
        raise ValueError(f"{key}: inconsistent task list or cap units")
    roster = entrants(data / "entrants.jsonl.gz")
    ids = _scope_ids(roster)
    if (len(roster), len(ids["matched"])) != (audit["entrants"], audit["matched_count"]):
        raise ValueError(f"{key}: inconsistent board audit roster")
    for rule in RULES:
        leaders = {e.id for e in roster.values() if e.ranks[rule] == 1}
        if leaders != set(audit["leader_ids"][rule]) or len(leaders) != audit["leader_counts"][rule]:
            raise ValueError(f"{key}: inconsistent audit leaders for {rule}")
    by_cap = primary(data / "primary.jsonl.gz", roster=roster, task_count=len(tasks))
    if set(by_cap) != set(audit["all_caps_points"]) or len(by_cap) * len(roster) * len(RULES) != audit["cases"]:
        raise ValueError(f"{key}: audit case count or caps disagree with primary case file")
    scopes = {}
    for scope, scope_ids in ids.items():
        if not scope_ids:
            continue
        panels = {str(cap): p if scope == "all" else select(p, scope_ids) for cap, p in by_cap.items()}
        scopes[scope] = BoardPanels(name, unit, panels)
    _verify_summaries(data, key, scopes)
    directions = inverse(data / "inverse.jsonl.gz", matched_ids=ids["matched"])
    for domain, values in directions.items():
        counts = {k: sum(getattr(d, k) for d in values.values()) for k in vars(next(iter(values.values())))}
        counts["reversal"] = sum(d.mean_better and d.median_better for d in values.values())
        counts["both_finite_reversal"] = sum(d.mean_finite_better and d.median_finite_better for d in values.values())
        certified = audit["inverse_counts"][domain]
        if any(v != certified.get(k, 0) for k, v in counts.items()):
            raise ValueError(f"{key}: inconsistent inverse audit counts at {domain}")
    widths, pivotal = summarize(
        data / "inverse.jsonl.gz", flags=directions, task_count=len(tasks), ticks_per_point=audit["cap_ticks_per_point"],
    )
    return BoardView(audit, scopes, InverseBoard(name, directions), widths, pivotal)


def _write_figs(figures: Path, views: dict[str, BoardView]) -> list[Path]:
    main_caps = tuple(map(str, MAIN_CAP_POINTS))
    matched = [v.scopes["matched"] for v in views.values()]
    full = [v.scopes["all"] for v in views.values()]
    inverse_path = figures / "inverse.pdf"
    render_inverse([v.inverse for v in views.values()], STYLE, inverse_path)
    paths = [inverse_path]
    for name, boards, caps in (
        ("reachability", matched, main_caps),
        ("reachability-caps", matched, ("0", "1", "20")),
        ("reachability-extension", matched, ("30", "50", "100")),
        ("reachability-roster", full, main_caps),
    ):
        path = figures / f"{name}.pdf"
        render_reachability(boards, caps, STYLE, path)
        paths.append(path)
    return paths


def _write_tables(tables: Path, results: Path, views: dict[str, BoardView]) -> None:
    names = {k: BOARDS[k][0] for k in views}
    caps = tuple(map(str, MAIN_CAP_POINTS))
    matched = [v.scopes["matched"] for v in views.values()]
    board_table([(names[k], v.audit) for k, v in views.items()], tables / "boards.tex")
    paired_table(matched, caps, "mean", "median", tables / "paired.tex")
    all_caps = sorted({cap for v in views.values() for cap in v.scopes["matched"].panels}, key=int)
    supplement_paired(matched, all_caps, tables)
    interval_table([
        (names[k], v.audit["cap_ticks_per_point"], v.inverse.domains, v.intervals) for k, v in views.items()
    ], tables / "inverse-intervals.tex")
    odd = views["helm"]
    pivotal_table(odd.pivotal, odd.audit["cap_ticks_per_point"], tables / "pivotal.tex")
    labels = (("all", "Full roster"), ("matched", "Matched"), ("mean_top", "Mean top 20, no leaders"),
              *(pair[:2] for pair in STRATA))
    scope_table([(names[k], {label: v.scopes[s] for s, label in labels if s in v.scopes}) for k, v in views.items()],
                (*caps, "20"), tables / "reachability-strata.tex")
    ordinal = []
    for k, v in views.items():
        example = v.scopes["matched"].panels[caps[0]]
        counts = summarize_ordinal(
            results / k / "primary.jsonl.gz", ids=set(example.entrants),
            caps=set(PRIMARY_CAP_POINTS), task_count=example.task_count,
        )
        for cap, row in counts.items():
            panel = v.scopes["matched"].panels[str(cap)]
            if row["exact"] != reachability(panel, "borda").reached[-1]:
                raise ValueError(f"{k}: ordinal counts disagree with endpoint reachability at {cap} points")
        ordinal.append((names[k], example.size, counts))
    ordinal_table(ordinal, tables / "ordinal.tex")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=Path("analysis/results"))
    parser.add_argument("--out", type=Path, default=Path("presentation"))
    args = parser.parse_args()
    views = {key: _load_board(args.results, key) for key in BOARDS}
    paths = _write_figs(args.out / "figures", views)
    _write_tables(args.out / "tables", args.results, views)
    write_diagnostics(args.results, args.out / "tables", {key: view.audit for key, view in views.items()})
    for file in paths:
        audit = check(file, placed_width_tex_pt=PLACED_TEX_PT, min_tex_pt=MIN_TEX_PT)
        print(f"{file}: {audit.text_spans} vector text spans, min {audit.smallest_placed_tex_pt:.2f} TeX pt at 5.5 in")


if __name__ == "__main__":
    main()
