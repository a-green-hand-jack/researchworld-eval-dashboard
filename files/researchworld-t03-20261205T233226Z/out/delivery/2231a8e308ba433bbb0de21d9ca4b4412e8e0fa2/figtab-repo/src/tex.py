"""LaTeX table fragments: a bare booktabs `tabular` (no caption, no float, no vertical rules).

paper-repo wraps it in `table` with the title above and includes it at natural size (no \\resizebox, so the
document's own font size, not a scaled one, is what the reader sees).
"""
import numpy as np


def esc(s):
    return str(s).replace("&", r"\&").replace("%", r"\%").replace("_", r"\_").replace("#", r"\#")


def tabular(header, rows, align, groups=None, colsep=None, size=None):
    """header: list of column titles; rows: list of lists of str (a row of None = \\midrule);
    groups: optional list of (title, first_col, last_col) 0-based, drawn with \\cmidrule;
    colsep: optional \\tabcolsep in pt, set inside a group around the tabular; size: optional font-size command (e.g. \\footnotesize) in the same group."""
    grp = colsep is not None or size is not None
    out = ([r"\begingroup" + (size or "") + (r"\setlength{\tabcolsep}{%gpt}" % colsep if colsep is not None else "")] if grp else [])
    out += [r"\begin{tabular}{" + align + "}", r"\toprule"]
    if groups:
        cells, c = [], 0
        for t, a, b in groups:
            cells += [""] * (a - c) + [r"\multicolumn{%d}{c}{%s}" % (b - a + 1, esc(t))]
            c = b + 1
        cells += [""] * (len(header) - c)
        out.append(" & ".join(cells) + r" \\")
        out.append("".join(r"\cmidrule(lr){%d-%d}" % (a + 1, b + 1) for _, a, b in groups))
    out.append(" & ".join(header) + r" \\")
    out.append(r"\midrule")
    for r in rows:
        out.append(r"\midrule" if r is None else " & ".join(r) + r" \\")
    out += [r"\bottomrule", r"\end{tabular}"] + ([r"\endgroup"] if grp else [])
    return "\n".join(out) + "\n"
