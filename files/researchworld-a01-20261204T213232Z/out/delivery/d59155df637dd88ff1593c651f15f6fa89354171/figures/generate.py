"""Render the paper's audit evidence from the certified analysis result files."""

import argparse
from collections import defaultdict
import csv
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path

from . import additional_tables as appendix
from . import diagnostics
from .audit_vector import audit
from .breadth import Case, Outcome, Pair, Panel, RULES, Status, compare
from .latex import BoardScope, figure_float, scope_tabular, table_float
from .ordering import Band, CapDomain, History, OrderingBoard, classify
from .ordering_plot import render_ordering
from .reachability import BoardPanel, FigureSize, paired_tabular, render_curves

BOARDS = ("helm", "openllm")
NAMES = {"helm": "HELM MMLU", "openllm": "Open LLM"}
ANCHORS = tuple(map(Fraction, (2, 5, 10)))
SIZE = FigureSize(397.485, 8.0)  # NeurIPS 2026 5.5 in, local legibility floor
PAIR_STATES = {
    Pair.LEFT_FEWER: "a_fewer", Pair.RIGHT_FEWER: "b_fewer", Pair.FINITE_TIE: "finite_tie",
    Pair.LEFT_ONLY: "a_only", Pair.RIGHT_ONLY: "b_only", Pair.NEITHER: "both_unreachable",
    Pair.UNRESOLVED: "unresolved",
}
FRONTIER_STATES = {
    "mean_fewer": Pair.LEFT_FEWER, "median_fewer": Pair.RIGHT_FEWER, "finite_tie": Pair.FINITE_TIE,
    "mean_only": Pair.LEFT_ONLY, "median_only": Pair.RIGHT_ONLY, "both_unreachable": Pair.NEITHER,
}


def rows(path: Path):
    with (gzip.open if path.suffix == ".gz" else open)(path, "rt", encoding="utf-8", newline="") as f:
        yield from csv.DictReader(f)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def outcome(row):
    status = row["status"]
    if status == "optimal":
        k = int(row["k"])
        if not (int(row["lower"]) == int(row["upper"]) == k and int(row["replay_margin"]) > 0):
            raise ValueError(f"Missing strict winning certificate: {row!r}")
        return Outcome(Status.FINITE, k)
    if status == "unreachable":
        if not (row["certificate"] == "all_tasks_fail" and int(row["lower"]) == int(row["tasks"]) + 1
                and int(row["replay_margin"]) <= 0):
            raise ValueError(f"Missing all-task failure replay: {row!r}")
        return Outcome(Status.UNREACHABLE)
    if status == "unresolved":
        return Outcome(Status.UNRESOLVED, lower=int(row["lower"]) if row["lower"] else None,
                       upper=int(row["upper"]) if row["upper"] else None)
    raise ValueError(f"Unknown analysis certificate status: {status!r}")


class Results:
    def __init__(self, root, board):
        self.root = root / board
        self.board = board
        self.meta = meta = read_json(self.root / "metadata.json")
        self.m = meta["task_count"]
        self.ranks = {}
        for row in rows(self.root / "entrants.csv.gz"):
            e = row["entrant"]
            if row["board"] != board or e in self.ranks:
                raise ValueError(f"Wrong board or duplicate rank row: {e}")
            rank = tuple(int(row[r + "_rank"]) for r in RULES)
            if bool(int(row["matched"])) != (2 <= min(rank) <= 20):
                raise ValueError(f"Inconsistent matched-cohort definition: {e}")
            self.ranks[e] = rank
        self.groups = {
            "all": tuple(self.ranks),
            "matched": tuple(e for e, rr in self.ranks.items() if 2 <= min(rr) <= 20),
            "mean_1": tuple(e for e, rr in self.ranks.items() if rr[0] == 1),
            "mean_2_20": tuple(e for e, rr in self.ranks.items() if 2 <= rr[0] <= 20),
            "mean_21_100": tuple(e for e, rr in self.ranks.items() if 21 <= rr[0] <= 100),
            "mean_101_plus": tuple(e for e, rr in self.ranks.items() if rr[0] >= 101),
        }
        if ({g: len(ee) for g, ee in self.groups.items()} != meta["groups"]
                or len(self.ranks) != meta["entrants"] or len(meta["tasks"]) != self.m):
            raise ValueError(f"Scope count fails metadata cross-check for {board}")

        case_rows = []
        for row in rows(self.root / "primary_cases.csv.gz"):
            if row["board"] != board or int(row["tasks"]) != self.m:
                raise ValueError(f"Primary case outside board/task scope: {row!r}")
            case_rows.append(Case(row["entrant"], row["rule"], Fraction(row["cap"]), outcome(row)))
        self.primary_rows = case_rows
        self.caps = tuple(sorted({c.cap for c in case_rows}))
        self.panel = Panel(self.m, self.groups["all"], self.caps, case_rows)
        self._cases = {(c.entrant, c.rule, c.cap): c.outcome for c in case_rows}
        self.matched_panel = self.panel_for("matched")
        self._check_endpoint_replay()
        self._check_primary_summaries()

    def _check_endpoint_replay(self):
        seen = set()
        for row in rows(self.root / "all_endpoint_cases.csv.gz"):
            key = row["entrant"], row["rule"], Fraction(row["cap"])
            a = self._cases[key]
            success = int(row["all_endpoint_margin"]) > 0
            if (row["board"] != self.board or int(row["tasks"]) != self.m or key in seen
                    or bool(int(row["all_endpoint_reachable"])) != success
                    or (a.status == Status.FINITE) != success or a.status == Status.UNRESOLVED
                    or row["certified_k"] != (str(a.k) if a.k is not None else "")):
                raise ValueError(f"All-task endpoint replay disagrees with primary certificate: {key!r}")
            seen.add(key)
        if len(seen) != len(self._cases):
            raise ValueError(f"Full endpoint replay does not include every case for {self.board}")

    def panel_for(self, group):
        entrants = self.groups[group]
        keep = set(entrants)
        return Panel(self.m, entrants, self.caps, (c for c in self.primary_rows if c.entrant in keep))

    def ordering(self):
        q = self.meta["precision_lattice"]
        point = Fraction(100, q)
        bands = defaultdict(list)
        for row in rows(self.root / "ordering_intervals.csv.gz"):
            a, b = int(row["lo_cap_int"]) * point, int(row["hi_cap_int"]) * point
            relation = FRONTIER_STATES[row["state"]]
            if row["board"] != self.board:
                raise ValueError(f"Wrong board in ordering case {row!r}")
            k = [Outcome(Status.FINITE, int(row[r + "_k"])) if row[r + "_k"] else Outcome(Status.UNREACHABLE)
                 for r in ("mean", "median")]
            if relation != compare(*k):
                raise ValueError(f"Ordering label differs from its recorded budgets: {row!r}")
            for cap in self.caps:
                if a <= cap <= b:
                    for j, r in enumerate(("mean", "median")):
                        if self._cases[row["entrant"], r, cap] != k[j]:
                            raise ValueError(f"Inverse frontier differs from primary budget at cap {cap}")
            bands[row["entrant"]].append(Band(a, b, True, True, relation))
        board = OrderingBoard(NAMES[self.board], CapDomain(Fraction(100), point), self.groups["matched"], bands)
        summary = read_json(self.root / "reversals.json")
        by_entrant = {(r["entrant"], Fraction(r["domain_max_points"])): r
                      for r in rows(self.root / "reversal_by_entrant.csv")}
        for end in (Fraction(20), board.domain.end):
            source, counts = summary[str(end)], board.counts_through(end)
            if (len(board.cohort) != source["n"] or counts[History.FINITE_REVERSAL] != source["finite_both_directions"]
                    or counts[History.FINITE_REVERSAL] + counts[History.ONE_SIDED_REVERSAL] != source["did_reverse"]):
                raise ValueError(f"Exact cap counts disagree with analysis summary at {end}")
            for e, seq in board.rows_through(end).items():
                seen = {b.state for b in seq}
                src = by_entrant[e, end]
                if (any(bool(int(src[k])) != (state in seen) for k, state in FRONTIER_STATES.items())
                        or bool(int(src["did_reverse"])) != (classify(seq) in (
                            History.ONE_SIDED_REVERSAL, History.FINITE_REVERSAL))):
                    raise ValueError(f"Exact cap comparison disagrees with per-entrant report at {e}, {end}")
        return board

    def scope(self):
        m = self.meta
        leaders = tuple(len(m["leaders"][r]) for r in RULES)
        if leaders != tuple(sum(rr[j] == 1 for rr in self.ranks.values()) for j in range(len(RULES))):
            raise ValueError(f"Baseline winner count fails entrant cross-check for {self.board}")
        helm = self.board == "helm"
        mean_error = m["mean_abs_max_error_0_to_1"]
        return BoardScope(
            NAMES[self.board], f"{m['version'] if helm else m['version'][:10]} ({m['date']})",
            "MMLU subjects" if helm else "displayed tests", self.m,
            "Exact match (0–100 points)" if helm else "Displayed scores (0–100 points)",
            "Model/method/split run" if helm else "Evaluation ID (eval_name)",
            m["entrants"], m["groups"]["matched"], leaders,
            "0" if mean_error == 0 else f"{mean_error:.2e}",
        )

    def _check_primary_summaries(self):
        panel = self.matched_panel
        reach = {(group, rule, cap): source.reachability(rule, cap)
                 for group, source in (("matched", panel), ("all", self.panel))
                 for rule in RULES for cap in source.caps}
        seen = set()
        for row in rows(self.root / "reachability.csv"):
            if row["group"] not in ("matched", "all"):
                continue
            key = row["group"], row["rule"], Fraction(row["cap"])
            r, k = reach[key], int(row["budget"])
            if (key + (k,) in seen or row["board"] != self.board or int(row["tasks"]) != self.m
                    or not 0 <= k <= self.m or r.n != int(row["n"]) or r.has_band
                    or int(row["unresolved"]) != 0 or r.certified[k] != int(row["reachable"])):
                raise ValueError(f"Reachability summary fails certified-case cross-check: {row!r}")
            seen.add(key + (k,))
        if len(seen) != len(reach) * (self.m + 1):
            raise ValueError(f"Incomplete budget grid in reachability summary for {self.board}")
        for row in rows(self.root / "paired.csv"):
            if row["group"] != "matched":
                continue
            pair = panel.paired(row["rule_a"], row["rule_b"], Fraction(row["cap"]))
            if sum(pair.values()) != int(row["n"]) or any(pair[s] != int(row[f]) for s, f in PAIR_STATES.items()):
                raise ValueError(f"Paired comparison summary fails certified-case cross-check: {row!r}")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def width_audit(path):
    report = audit(path, SIZE.width_tex_pt, SIZE.min_font_tex_pt)
    del report["file"]
    return report


def primary_figures(root: Path, out: Path):
    render_log = {}
    scores = [Results(root, b) for b in BOARDS]
    matched = [BoardPanel(NAMES[s.board], s.matched_panel) for s in scores]
    ordered = [s.ordering() for s in scores]
    scope = scope_tabular([s.scope() for s in scores])
    write(out / "tables/scope.tex", table_float(scope, "tab:scope", (
        r"Two pinned leaderboard snapshots and their analysis cohorts. Rank 1 counts the entrants "
        r"(including ties) under mean / median / Borda before intervention. The source-mean check is "
        r"the largest absolute difference from the published average over the full roster on $[0,1]$ "
        r"before rounding for the audit.")))

    asset = out / "assets/reachability.pdf"
    render_curves(matched, ANCHORS, SIZE, asset)
    render_log["assets/reachability.pdf"] = width_audit(asset)
    a = matched[1].cases.paired("mean", "median", Fraction(10))
    med_finite = sum(a[p] for p in (Pair.LEFT_FEWER, Pair.RIGHT_FEWER, Pair.FINITE_TIE))
    n_ol = len(matched[1].cases.entrants)
    reach_caption = (
        r"\textbf{Reaching first place and needing fewer tasks are different comparisons.} "
        r"Each step is the share of the same matched entrants that can become sole first using at "
        r"most the indicated number of task units against the full roster. The rightmost budget "
        r"uses all task units; any remaining deficit is unreachable. "
        f"At 10 points on Open LLM, {a[Pair.LEFT_ONLY]}/{n_ol} entrants are reachable under mean but not median, "
        f"yet median needs fewer tasks for {a[Pair.RIGHT_FEWER]}/{med_finite} entrants reachable under both rules."
    )
    write(out / "reachability.tex", figure_float("figures/assets/reachability.pdf", "fig:reachability", reach_caption))
    write(out / "tables/paired.tex", table_float(
        paired_tabular(matched, ANCHORS, (("mean", "median"),)), "tab:paired", (
            r"Paired minimum-breadth comparisons for mean (A) versus median (B). "
            r"Caps are additive points per task. Fewer and tied compare finite minima; "
            r"only A or B means the other rule cannot reach sole first even at the all-task budget. "
            r"Neither means both are unreachable; unclear denotes an undetermined relation.")))

    asset = out / "assets/ordering.pdf"
    rowmap = render_ordering(ordered, Fraction(20), SIZE, asset)
    render_log["assets/ordering.pdf"] = width_audit(asset)
    first_twenty = [b.counts_through(Fraction(20)) for b in ordered]
    lead = (r"\textbf{A reversal within 20 points usually requires one-sided reachability.} "
            if all(c[History.ONE_SIDED_REVERSAL] > c[History.FINITE_REVERSAL] for c in first_twenty)
            else r"\textbf{Mean and median comparisons over the cap domain.} ")
    order_caption = lead + (
        r"Each row tracks one matched entrant over all caps in the displayed range on the comparison "
        r"lattice. Saturated colors indicate unequal finite breadth; hatching indicates that only "
        r"one rule can reach first place. A reversal is a strict advantage in both directions for the "
        r"same entrant. Both-finite reversals have both rules reachable at the two witnessing caps; "
        r"one-sided reversals need at least one witness where only one rule is reachable. Header counts "
        r"refer to the entire cohort for the two cap domains, not just the sampled caps of "
        r"Figure~\ref{fig:reachability}. A tick marks a state confined to one cap."
    )
    write(out / "ordering.tex", figure_float("figures/assets/ordering.pdf", "fig:ordering", order_caption))
    write(out / "ordering-rows.json", json.dumps(rowmap, indent=2, ensure_ascii=False) + "\n")
    return scores, matched, ordered, render_log


def supplement(scores, matched, ordered, out, checks):
    def make_curves(stem, panels, caps, caption, unit="points", zoom_ticks=None):
        rel = f"assets/{stem}.pdf"
        render_curves(panels, tuple(map(Fraction, caps)), SIZE, out / rel, cap_unit=unit,
                      zoom_percent_ticks=zoom_ticks)
        if not all(p.cases.reachability(r, Fraction(c)).undetermined_at_full_budget == 0
                   for p in panels for c in caps for r in RULES):
            raise ValueError(f"Uncertain all-task reachability in {stem}")
        checks[rel] = width_audit(out / rel)
        write(out / f"{stem}.tex", figure_float("figures/" + rel, f"fig:{stem}", caption))
        return f"{stem}.tex"

    # Absolute-percent display windows chosen to expose the small full-roster
    # shares. The renderer rejects a window that would clip any outcome.
    all_entrant_ticks = {
        (NAMES["helm"], 2): (0, 5, 10), (NAMES["helm"], 5): (0, 10, 20, 30),
        (NAMES["helm"], 10): (0, 20, 40, 60),
        (NAMES["openllm"], 2): (0, 0.25, 0.5), (NAMES["openllm"], 5): (0, 0.5, 1),
        (NAMES["openllm"], 10): (0, 3, 6),
    }
    sections = [[
        make_curves("reachability-additive", matched, (0, 1, 20), (
            r"Remaining primary additive caps and the zero-cap check. Shares use the same matched entrants "
            r"as Figure~\ref{fig:reachability}. The right endpoint uses every task.")),
        make_curves("reachability-wide-caps", matched, (30, 50, 100), (
            r"Extended additive caps and the all-to-ceiling response (100 points). The rightmost budget "
            r"still permits selecting every task; 100 points is an endpoint check, not a training estimate.")),
        make_curves("reachability-all", [BoardPanel(NAMES[s.board], s.panel) for s in scores], (2, 5, 10), (
            r"Reachability when the eligible targets are all entrants. Vertical scales differ by panel to show "
            r"small shares; ticks are absolute percentages of the board's full roster and include zero. "
            r"The rightmost budget uses all tasks. Rival rosters are unchanged and zero-task wins are already "
            r"sole first. Compare Figure~\ref{fig:reachability} for the matched cohort."),
                    zoom_ticks=all_entrant_ticks),
        *appendix.rank_strata(scores, out, rows, write, NAMES),
    ]]
    pair_paths = []
    for b in matched:
        slug = "helm" if b.name == NAMES["helm"] else "openllm"
        cap = (f"{b.name}: paired outcomes for all rule pairs and additive caps. Fewer and tied compare "
               "finite minimum breadth. A/B only means the other rule cannot reach sole first. Neither "
               "means both are unreachable. Denominators are the same matched entrants at every cap.")
        dest = f"tables/paired-{slug}.tex"
        write(out / dest, table_float(paired_tabular((b,), b.cases.caps), f"tab:paired-{slug}", cap))
        pair_paths.append(dest)
    sections[0].extend(pair_paths)
    rel = "assets/ordering-full.pdf"
    rowmap = render_ordering(ordered, Fraction(100), SIZE, out / rel)
    if rowmap != read_json(out / "ordering-rows.json"):
        raise ValueError("Full and cropped ordering plots must keep the same row order")
    checks[rel] = width_audit(out / rel)
    write(out / "ordering-full.tex", figure_float("figures/" + rel, "fig:ordering-full", (
        r"Ordering histories through the all-to-ceiling cap, in the same row order as Figure~\ref{fig:ordering}. "
        r"The orange/blue fills distinguish finite breadth; hatched strips indicate only one rule is reachable. "
        r"Small near-zero windows are shown at a larger scale in the main figure.")))
    sections.append(["ordering-full.tex", appendix.pivotal_helm(scores[0], out, rows, write, rowmap[NAMES["helm"]]),
                     appendix.even_median_control(scores[1], out, rows, write),
                     appendix.precision_reversals(scores, out, read_json, write, NAMES)])

    diagnostics.targeting_table(scores, out, rows, write, NAMES)
    diagnostics.borda_roster_table(scores, out, rows, read_json, write, NAMES)
    sections += [[diagnostics.targeting_table(scores, out, rows, write, NAMES, fixed_budget=True),
                  diagnostics.targeting_table(scores, out, rows, write, NAMES, all_caps=True)],
                 [diagnostics.borda_bound_table(scores, out, rows, write, NAMES),
                  diagnostics.borda_roster_table(scores, out, rows, read_json, write, NAMES, all_caps=True)],
                 [diagnostics.response_table(scores, out, rows, write, NAMES),
                  appendix.task_omission(scores, out, rows, write, NAMES),
                  appendix.ties_identity(scores, out, rows, read_json, write, NAMES)]]

    headroom = []
    for s in scores:
        records = []
        for r in rows(s.root / "sensitivity_cases.csv.gz"):
            if r["scenario"] != "headroom":
                continue
            if r["cap_unit"] != "percent_headroom" or r["population"] != "matched" or int(r["tasks"]) != s.m:
                raise ValueError(f"Headroom sensitivity disagrees with display scope: {r!r}")
            records.append(Case(r["entrant"], r["rule"], Fraction(r["cap"]), outcome(r)))
        caps = tuple(sorted({r.cap for r in records}))
        headroom.append(BoardPanel(NAMES[s.board], Panel(s.m, s.groups["matched"], caps, records)))
    sections.append([make_curves(f"headroom-{i}", headroom, caps, (
        r"Reachability under headroom-fraction responses. A cap is the stated fraction of each task's "
        r"remaining score headroom, not an additive number of points on its scale. Targets and opponents "
        r"match the primary analysis; each rightmost step allows every task."), unit="percent_headroom")
        for i, caps in enumerate(((5, 10, 20), (35, 50, 75)), 1)])
    tex = "\n\\clearpage\n".join("\n".join(r"\input{figures/" + f + "}" for f in group) for group in sections)
    write(out / "supplement.tex", "% Include once in the paper appendix.\n" + tex + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--results", type=Path, default=Path("analysis/results"))
    ap.add_argument("--out", type=Path, default=Path("figures"))
    args = ap.parse_args()
    scores, matched, ordered, checks = primary_figures(args.results, args.out)
    supplement(scores, matched, ordered, args.out, checks)
    files = ["metadata.json", "entrants.csv.gz", "primary_cases.csv.gz", "reachability.csv", "paired.csv",
             "ordering_intervals.csv.gz", "reversal_by_entrant.csv", "reversals.json", "targeting_summary.csv",
             "all_endpoint_cases.csv.gz", "sensitivity_cases.csv.gz", "sensitivity_deltas.csv.gz",
             "sensitivity_settings.json", "precision-1000000000/reversals.json", "precision-100000000000000/reversals.json"]
    use = [(b, f) for b in BOARDS for f in files] + [("helm", "inverse_frontiers.csv.gz"),
                                                    ("openllm", "upper_median_cases.csv.gz")]
    manifest = {
        "source_files_sha256": {f"{b}/{f}": hashlib.sha256((args.results / b / f).read_bytes()).hexdigest()
                                for b, f in use},
        "vector_typography": checks,
    }
    write(args.out / "manifest.json", json.dumps(manifest, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
