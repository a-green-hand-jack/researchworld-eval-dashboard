"""Appendix long table: the evidence behind every cell of Table 1.

One row per (dataset, model, arm, conclusion) from cell_tests, at the budget that decided the cell (the same row
Table 1 reads, figtab/verdicts.py): pass share of non-tied instances with its exact 95% interval, number of
non-tied / all explained instances, share over all instances, tied share, state, and R (runs per instance of
that cell, R_native of r10_cell_tests: the verdicts here are those of the native R; the R=10 re-test is not shown). Conclusions: top-1, top-3 and both
jointly ("both"). Arm B at 2d is marked: rank-aware solver. Formatting only.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style, verdicts as V  # noqa: E402

CONC = {"top1": "top-1", "top3": "top-3", "all": "both"}
ARM = {"B": "B", "A_K": r"A\_K", "D": "D"}


def runs(rt, ds, m, arm, r):
    """R of the row r (its native number of runs per instance), from r10_cell_tests."""
    x = rt[(rt.dataset == ds) & (rt.model == m) & (rt.arm == arm) & (rt.budget_label == r.budget_label)
           & (rt.conclusion == r.conclusion)]
    if len(x) != 1:
        raise ValueError(f"r10_cell_tests: {len(x)} rows for {ds} {m} {arm} {r.budget_label} {r.conclusion}")
    return int(x.R_native.iloc[0])


def deciding(ct, ds, d, m, arm, c):
    if c == "all":  # joint share, read at the larger of the budgets that decided top-1 and top-3
        rs = [deciding(ct, ds, d, m, arm, x) for x in ("top1", "top3")]
        if any(r is None for r in rs):
            return None
        return V.at_label(ct, ds, m, arm, "all", max(rs, key=lambda r: r.budget_evals).budget_label)
    if arm == "B" or (arm == "D" and d <= 11):
        lab, r = V.min_sufficient(ct, ds, m, arm, c)
        return r
    if arm == "A_K":
        return V.at_label(ct, ds, m, arm, c, "default")
    return V.at_label(ct, ds, m, arm, c, "500 (A_P stand-in)")


def main(results_dir, out):
    ct, src = io.load(results_dir, "cell_tests")
    rt, _ = io.load(results_dir, "r10_cell_tests")
    cells = sorted(ct.groupby(["dataset", "d", "model"]).size().index,
                   key=lambda t: (t[1], t[0], style.MODEL_ORDER.index(t[2])))
    lines = [r"{\setlength{\tabcolsep}{2pt}\begin{longtable}{@{}lllllrrrrrl@{}}", r"\toprule",
             r"Dataset & Model & Arm & Measure & Budget & Pass share [95\% CI] & $n$ non-tied / all & All & Tied & $R$ & State \\",
             r"\midrule", r"\endhead"]
    prev, n = None, 0
    for ds, d, m in cells:
        if prev is not None and ds != prev:
            lines.append(r"\midrule")
        prev = ds
        for arm in ("B", "A_K", "D"):
            if arm == "A_K" and d <= 11:
                continue
            for c in ("top1", "top3", "all"):
                r = deciding(ct, ds, d, m, arm, c)
                if r is None:
                    continue
                lab = io.tex_label(r.budget_label).replace(" (A\\_P stand-in)", " (A\\_P)") + (r"$^\ddagger$" if arm == "B" and r.budget_label == "2d" else "")
                lines.append(f"{style.SHORT.get(ds, ds)} & {m} & {ARM[arm]} & {CONC[c]} & {lab} & "
                             f"{r.pass_share:.2f} [{r.ci_lo:.2f}, {r.ci_hi:.2f}] & {int(r.n_non_tied)} / {int(r.n_instances)} & "
                             f"{r.all_share:.2f} & {100 * r.tied_share:.0f}\\% & {runs(rt, ds, m, arm, r)} & {'--' if c == 'all' else V.STATE_WORD[r.test]} \\\\")
                n += 1
    lines += [r"\bottomrule", r"\end{longtable}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"Table1b <- {src}; rows={n}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
