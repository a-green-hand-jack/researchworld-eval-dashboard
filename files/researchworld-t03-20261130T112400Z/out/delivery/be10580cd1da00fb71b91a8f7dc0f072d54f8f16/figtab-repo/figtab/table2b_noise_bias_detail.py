"""Appendix long table: every row of noise_bias_strict (Table 2 in full).

One row per dataset x model x arm x budget: R (runs per instance), number of non-tied instances and the pass
share [95% CI] of "all R runs give the same top-1" (noise) = "all R runs give the exact top-1" (bias): analysis
delivers both with identical values and intervals in all rows, checked here. "exact": the budget enumerates all
coalitions, so there is no run-to-run variance by construction. Formatting only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

ARM = {"A_K": r"A\_K", "A_P": r"A\_P", "B": "B", "D": "D"}


def cell(v, lo, hi):
    return f"{v:.2f} [{lo:.2f}, {hi:.2f}]"


def main(results_dir, out):
    nb, src = io.load(results_dir, "noise_bias_strict")
    if not ((nb.bias_unanimous == nb.noise_unanimous) & (nb.bias_unanimous_lo == nb.noise_lo)
            & (nb.bias_unanimous_hi == nb.noise_hi)).all():
        raise ValueError("noise_bias_strict: bias_unanimous differs from noise_unanimous; Table 2b needs two columns again")
    nb = nb.assign(mi=nb.model.map(style.MODEL_ORDER.index), ai=nb.arm.map(list(ARM).index))
    nb = nb.sort_values(["d", "dataset", "mi", "ai", "n_coalitions"])
    lines = [r"{\setlength{\tabcolsep}{3pt}\begin{longtable}{@{}llllrrl@{}}", r"\toprule",
             r"Dataset ($d$) & Model & Arm & Budget & $R$ & $n$ non-tied & Noise = bias [95\% CI] \\", r"\midrule", r"\endhead"]
    prev = None
    for r in nb.itertuples():
        if prev is not None and r.dataset != prev:
            lines.append(r"\midrule")
        prev = r.dataset
        v = cell(r.noise_unanimous, r.noise_lo, r.noise_hi)
        lines.append(f"{style.SHORT.get(r.dataset, r.dataset)} ({int(r.d)}) & {r.model} & {ARM[r.arm]} & "
                     f"{io.tex_label(r.budget_label)} & {'exact' if r.enumerates_exactly else int(r.R)} & {int(r.n_non_tied)} & {v} \\\\")
    lines += [r"\bottomrule", r"\end{longtable}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"Table2b <- {src}; rows={len(nb)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
