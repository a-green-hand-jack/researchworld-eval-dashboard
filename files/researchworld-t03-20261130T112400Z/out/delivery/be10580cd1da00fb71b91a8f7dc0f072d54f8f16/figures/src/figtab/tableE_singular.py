"""Appendix table: share of arm-B runs whose Kernel SHAP normal matrix is singular, by cell and budget.

Reads singular_runs (analysis): one row per dataset x model x n_coalitions with the number of runs and of singular
runs. Columns are the budgets as multiples of d (2d, 4d, 8d, 16d) and the library default; "n" is the number of runs
behind the 2d column (it differs between cells: instance counts differ). A blank is a budget with no row in singular_runs (not recorded for that cell, not zero).
Singular runs are solved by the minimum-norm solution (rank-aware arm B). Formatting only.
"""
import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

COLS = ["2d", "4d", "8d", "16d", "default"]


def col_of(n, d):
    for m in (2, 4, 8, 16):
        if n == m * d:
            return f"{m}d"
    return "default" if n > 16 * d else None


def fmt(v):
    if v == 0:
        return "0"
    p = 100 * v
    return f"{p:.1f}" if p >= 1 else f"{p:.2f}"


def main(results_dir, out):
    sr, src = io.load(results_dir, "singular_runs")
    sr = sr.copy()
    sr["col"] = [col_of(n, d) for n, d in zip(sr.n_coalitions, sr.d)]
    if sr.col.isna().any():
        raise ValueError(f"budgets not recognised: {sorted(set(sr[sr.col.isna()].n_coalitions))}")
    sr["mi"] = sr.model.map(style.MODEL_ORDER.index)
    cells = sr.drop_duplicates(["dataset", "model"]).sort_values(["d", "dataset", "mi"])
    lines = [r"{\setlength{\tabcolsep}{4pt}\begin{tabular}{@{}llrrrrrrr@{}}", r"\toprule",
             r" & & & \multicolumn{5}{c}{singular runs, \%, at budget} \\", r"\cmidrule(lr){4-8}",
             r"Dataset ($d$) & Model & $n$ runs at $2d$ & " + " & ".join(COLS) + r" \\", r"\midrule"]
    prev = None
    for r in cells.itertuples():
        if prev is not None and r.dataset != prev:
            lines.append(r"\midrule")
        prev = r.dataset
        g = sr[(sr.dataset == r.dataset) & (sr.model == r.model)].set_index("col")
        vals = [fmt(g.singular_share[c]) if c in g.index else "" for c in COLS]
        lines.append(f"{style.SHORT.get(r.dataset, r.dataset)} ({int(r.d)}) & {r.model} & {int(g.n_runs['2d'])} & " + " & ".join(vals) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableE <- {src}; rows={len(cells)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
