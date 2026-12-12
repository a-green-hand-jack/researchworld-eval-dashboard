"""Native LaTeX table fragments; captions and float placement are external."""

from __future__ import annotations

from itertools import combinations
from pathlib import Path
from typing import Sequence

from .evidence import RULE_NAMES, RULES, paired, reachability
from .interval_widths import IntervalWidth, Pivotal, pt_range
from .reachability import BoardPanels
from .read_results import DOMAINS, Directions


_LATEX = {
    "\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "#": r"\#", "$": r"\$",
    "%": r"\%", "&": r"\&", "_": r"\_", "^": r"\textasciicircum{}", "~": r"\textasciitilde{}",
}


def latex(text: str) -> str:
    return "".join(_LATEX.get(c, c) for c in text)


def _row(*cells: str | int) -> str:
    return " & ".join(str(c) for c in cells) + r" \\"


def paired_table(
    boards: Sequence[BoardPanels], cap_keys: Sequence[str], left: str, right: str, output: Path,
) -> None:
    """A grouped exact comparison table for one fixed ordered rule pair."""
    left_name, right_name = RULE_NAMES[left], RULE_NAMES[right]
    rows = [
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} r rr rrr r @{}}",
        r"\toprule",
        _row("", r"\multicolumn{2}{c}{Only one reachable}", r"\multicolumn{3}{c}{Both reachable}", ""),
        r"\cmidrule(lr){2-3}\cmidrule(lr){4-6}",
        _row("Cap (pts)", left_name, right_name, f"{left_name} fewer", "Tie", f"{right_name} fewer", "Neither"),
        r"\midrule",
    ]
    for i, board in enumerate(boards):
        if i:
            rows.append(r"\addlinespace")
        sizes = {board.panels[cap].size for cap in cap_keys}
        if len(sizes) != 1:
            raise ValueError(f"{board.name} cohort size changes across additive caps")
        rows.append(r"\multicolumn{7}{@{}l}{\textbf{" + latex(board.name) + "} "
                    + f"($n={sizes.pop():,}$)" + r"} \\")
        for cap in cap_keys:
            counts = paired(board.panels[cap], left, right)
            if counts.unresolved:
                raise ValueError(f"{board.name}, {cap}: unresolved paired budgets")
            rows.append(_row(
                latex(cap), counts.only_left, counts.only_right, counts.left_fewer_finite,
                counts.equal_finite, counts.right_fewer_finite, counts.neither,
            ))
    rows.extend((r"\bottomrule", r"\end{tabular*}"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(rows) + "\n", encoding="utf-8")


def _write(path: Path, rows: Sequence[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def board_table(boards: Sequence[tuple[str, dict]], output: Path) -> None:
    first, second = (audit for _, audit in boards)
    rows = [
        r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l p{.28\linewidth} p{.31\linewidth} @{}}",
        r"\toprule",
        _row("", *(r"\textbf{" + latex(name) + "}" for name, _ in boards)),
        r"\midrule",
        _row("Snapshot", first["release"], r"\texttt{" + latex(second["release"][:7]) + "}"),
        _row("Release date", *(a["date"] for _, a in boards)),
        _row("Task units", f'{len(first["tasks"])} MMLU subjects', f'{len(second["tasks"])} benchmark components'),
        _row("Scores (0--100 points)", "Exact match", "Displayed scores"),
        _row("Entrant identifier", "Model key in run specs", r"Evaluation ID (\texttt{eval\_name})"),
        _row("Full target roster", *(f'{a["entrants"]:,}' for _, a in boards)),
        _row("Matched targets", *(f'{a["matched_count"]:,}' for _, a in boards)),
        _row("Opponents per target", *(f'{a["entrants"]-1:,}' for _, a in boards)),
        _row("Rank-1 entrants (M / Md / B)", *(" / ".join(str(a["leader_counts"][r]) for r in RULES) for _, a in boards)),
    ]
    errors = [max(a["official_max_abs_error_native"].values()) for _, a in boards]
    fmt = []
    for error_in_points in (errors[0] * 100, errors[1]):
        mantissa, exponent = f"{error_in_points:.2e}".split("e")
        fmt.append(f"${mantissa}\\times 10^{{{int(exponent)}}}$")
    rows.extend((_row("Max. source mean error (pts)", *fmt), r"\bottomrule", r"\end{tabular*}"))
    _write(output, rows)


def interval_table(
    boards: Sequence[tuple[str, int, dict[str, dict[str, Directions]], dict[str, dict[str, IntervalWidth]]]],
    output: Path,
) -> None:
    rows = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l l r r r @{}}", r"\toprule",
            _row("Cap domain (pts)", "Reversal type", "Entrants", "Mean lower (pts)", "Median lower (pts)"), r"\midrule"]
    for i, (name, tick_scale, flags, widths) in enumerate(boards):
        if i:
            rows.append(r"\addlinespace")
        rows.append(r"\multicolumn{5}{@{}l}{\textbf{" + latex(name) + r"}} \\")
        for key, domain in zip(DOMAINS, ("0--20", "0--100")):
            is_finite = lambda id_: flags[key][id_].mean_finite_better and flags[key][id_].median_finite_better
            for finite, label in ((True, "Finite"), (False, "Extended-only")):
                values = [v for id_, v in widths[key].items() if is_finite(id_) == finite]
                rows.append(_row(
                    domain, label, len(values), pt_range([v.mean for v in values], tick_scale),
                    pt_range([v.median for v in values], tick_scale),
                ))
    rows.extend((r"\bottomrule", r"\end{tabular*}"))
    _write(output, rows)


def pivotal_table(pivotal: dict[str, Pivotal], ticks_per_point: int, output: Path) -> None:
    rows = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l r r r @{}}", r"\toprule",
            _row("Median attainable by cap", "Targets", "Required subjects", "First attainable cap (pts)"), r"\midrule"]
    for key in (20, 100):
        subset = [p for p in pivotal.values() if p.onset_ticks is not None and p.onset_ticks <= key * ticks_per_point]
        deficits = [p.tasks_needed for p in subset]
        onset = [p.onset_ticks for p in subset]
        task_range = f"{min(deficits)}--{max(deficits)}" if deficits else "--"
        rows.append(_row(f"{key} points", len(subset), task_range, pt_range(onset, ticks_per_point)))
    blocked = sum(p.ceiling_blocked for p in pivotal.values())
    rows.extend((_row("Blocked at the score ceiling", blocked, "--", "--"), r"\bottomrule", r"\end{tabular*}"))
    _write(output, rows)


def scope_table(boards: Sequence[tuple[str, dict[str, BoardPanels]]], cap_keys: Sequence[str], output: Path) -> None:
    # Counts at k=m; denominators are different across target scopes, but
    # every comparison holds the full opponent roster for that board fixed.
    rows = [r"\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}} l r " + "r" * len(cap_keys) + r" @{}}",
            r"\toprule", _row("Target scope", "Targets", *[f"{cap} pts" for cap in cap_keys]), r"\midrule"]
    width = 2 + len(cap_keys)
    for i, (board, scopes) in enumerate(boards):
        if i:
            rows.append(r"\addlinespace")
        rows.append(r"\multicolumn{" + str(width) + r"}{@{}l}{\textbf{" + latex(board) + r"}} \\")
        for scope, values in scopes.items():
            counts = ["/".join(str(reachability(values.panels[k], rule).reached[-1]) for rule in RULES) for k in cap_keys]
            rows.append(_row(scope, f"{values.panels[cap_keys[0]].size:,}", *counts))
    rows.extend((r"\bottomrule", r"\end{tabular*}"))
    _write(output, rows)


def supplement_paired(boards: Sequence[BoardPanels], cap_keys: Sequence[str], directory: Path) -> list[Path]:
    files = []
    for left, right in combinations(RULES, 2):
        output = directory / f"paired-{left}-{right}-all-caps.tex"
        paired_table(boards, cap_keys, left, right, output)
        files.append(output)
    return files
