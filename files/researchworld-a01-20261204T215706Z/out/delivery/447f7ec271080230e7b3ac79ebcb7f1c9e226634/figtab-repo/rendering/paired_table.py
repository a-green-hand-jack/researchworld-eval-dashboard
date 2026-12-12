"""Compact LaTeX tabular fragment; caption, wrapper, and label stay in paper."""

from __future__ import annotations

from collections.abc import Sequence

from reachability import RULES, BoardRow, Rule


def tex_escape(text: str) -> str:
    escapes = {
        "&": r"\&", "%": r"\%", "$": r"\$", "#": r"\#", "_": r"\_",
        "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}", "\\": r"\textbackslash{}",
    }
    return "".join(escapes.get(s, s) for s in text)


def paired_table(
    rows: Sequence[BoardRow],
    caps: Sequence[str],
    *,
    cap_label: str = "Cap (points)",
    pairs: Sequence[tuple[Rule, Rule]] | None = None,
) -> str:
    """Count comparable first-place budgets on identical targets and settings.

    `Only` means that rule alone is reachable with all tasks; `Fewer` compares
    two finite budgets. Neither `Impossible` nor `Unresolved` is a finite tie.
    The unresolved column is shown if any displayed comparison contains one.
    """
    if not rows or not caps:
        raise ValueError("need at least one board and cap")
    counts = [[c.paired_counts() for c in r.cells] for r in rows]
    if pairs is None:
        pairs = tuple(counts[0][0]) if counts[0] else ()
    if not pairs or len(set(pairs)) != len(pairs):
        raise ValueError("distinct comparison pairs required")
    if any(left not in RULES or right not in RULES or RULES.index(left) >= RULES.index(right)
           for left, right in pairs):
        raise ValueError("pair order must follow mean, median, Borda")
    show_unresolved = any(c[p]["unresolved"] for r in counts for c in r for p in pairs)
    cols = "@{}llrrrrrr" + ("r" if show_unresolved else "") + "@{}"
    ncols = 9 if show_unresolved else 8
    end = " " + r"\\"
    out = [
        "% Generated tabular fragment; requires booktabs; no font-size or width scaling.",
        rf"\begin{{tabular}}{{{cols}}}",
        r"\toprule",
        r" & & \multicolumn{2}{c}{Left rule} & \multicolumn{2}{c}{Right rule}"
        r" & \multicolumn{2}{c}{Ties}" + (" &" if show_unresolved else "") + end,
        r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(l){7-8}",
        tex_escape(cap_label) + r" & Left / right & Only & Fewer & Only & Fewer & Finite & $\infty$"
        + (" & Unresolved" if show_unresolved else "") + end,
    ]
    keys = (
        "left_only_reachable", "left_fewer_tasks", "right_only_reachable", "right_fewer_tasks",
        "equal_finite", "both_impossible",
    ) + (("unresolved",) if show_unresolved else ())
    for row, row_counts in zip(rows, counts, strict=True):
        if len(row.cells) != len(caps):
            raise ValueError(f"{row.name!r} does not supply one cell per cap")
        first = row.cells[0]
        if any(c.ids != first.ids or c.m != first.m for c in row.cells):
            raise ValueError(f"caps must share task count and target IDs for {row.name!r}")
        out.extend([
            r"\midrule",
            rf"\multicolumn{{{ncols}}}{{@{{}}l}}{{\textbf{{{tex_escape(row.name)}}} ($n={first.n}$)}}" + end,
        ])
        for ci, (cap, cell) in enumerate(zip(caps, row_counts, strict=True)):
            if ci:
                out.append(r"\addlinespace[2pt]")
            for i, (left, right) in enumerate(pairs):
                counts_ = cell[left, right]
                names = f"{left.capitalize()} / {right.capitalize() if right == 'borda' else right}"
                out.append(" & ".join([tex_escape(cap) if not i else "", names,
                                       *(str(counts_[k]) for k in keys)]) + end)
    out += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(out) + "\n"
