"""Table 1 (claims C1-C3): the verdict of each dataset x model cell, as a booktabs LaTeX fragment.

Reads cell_tests (analysis's per-budget test: pass / inconclusive / fail from the Clopper-Pearson interval of the
pass share of the non-tied instances against 0.90) through figtab/verdicts.py; this script only picks rows and
formats. One row per dataset x model; for each of the two pre-stated conclusions (top-1, top-3 set):
  B            : smallest budget of 2d..16d / shipped default at which the cell passes; `none` if it fails at the
                 default, `inconclusive` if it never passes and does not fail (too few non-tied instances). 2d is
                 marked: arm B at 2d uses the rank-aware solver (singular normal matrix in 16-22% of its runs).
  A_K default  : pass / inconclusive / fail (d >= 12); `exact` for d <= 11 (the default enumerates).
  tied         : tied share (tau = 0.05) of the instances at the A_K default (d >= 12): what the pass share leaves out.
  A_P stand-in : arm D at 500 coalitions, same states (d >= 12); for d <= 11 the same arm marked with a section sign (not validated against the library).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style, verdicts as V  # noqa: E402

DAG = r"$^\ddagger$"
UNV = r"$^\S$"


INC = r"\textit{inconclusive}"


def word(state):
    return {"pass": "pass", "inconclusive": INC, "fail": "fail"}[state]


def b_text(ct, ds, m, arm, c):
    lab, _ = V.min_sufficient(ct, ds, m, arm, c)
    if lab is None:
        return "n/a"
    if lab == "inconclusive":
        return INC
    return io.tex_label(lab) + (DAG if lab == "2d" and arm == "B" else "")


def main(results_dir, out):
    ct, src = io.load(results_dir, "cell_tests")
    vt, _ = io.load(results_dir, "verdict_table")
    bad = V.disagreements(ct, vt)
    if bad:
        raise SystemExit(f"cell_tests rule and verdict_table disagree: {bad}")
    cells = sorted(ct.groupby(["dataset", "d", "model"]).size().index,
                   key=lambda t: (t[1], t[0], style.MODEL_ORDER.index(t[2])))
    lines = [r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}llccccccc@{}}", r"\toprule",
             r" & & \multicolumn{2}{c}{B: min.\ budget} & \multicolumn{2}{c}{A\_K default} & tied \%, A\_K & \multicolumn{2}{c}{A\_P stand-in} \\",
             r"\cmidrule(lr){3-4}\cmidrule(lr){5-6}\cmidrule(lr){8-9}",
             r"Dataset ($d$) & Model & top-1 & top-3 & top-1 & top-3 & top-1 / top-3 & top-1 & top-3 \\", r"\midrule"]
    prev = None
    for ds, d, m in cells:
        if prev is not None and ds != prev:
            lines.append(r"\midrule")
        prev = ds
        parts = [b_text(ct, ds, m, "B", c) for c in ("top1", "top3")]
        if d >= 12:
            ak = [V.at_label(ct, ds, m, "A_K", c, "default") for c in ("top1", "top3")]
            parts += [word(r.test) for r in ak] + [" / ".join(f"{100 * r.tied_share:.0f}" for r in ak)]
            ap = [V.at_label(ct, ds, m, "D", c, "500 (A_P stand-in)") for c in ("top1", "top3")]
            parts += [word(r.test) for r in ap]
        else:
            parts += ["exact"] * 2 + ["--"]
            # d <= 11: the permutation default is represented by arm D at 500 coalitions, not validated against the
            # library there (analysis: standin_validated_vs_library = False); Pima enumerates and has no row
            ap = [V.at_label(ct, ds, m, "D", c, "500 (A_P stand-in)") for c in ("top1", "top3")]
            parts += [word(r.test) + UNV if r is not None else "n/a" for r in ap]
        mark = r"$^\dagger$" if m == "MLP" else ""
        lines.append(f"{style.SHORT.get(ds, ds)} ({int(d)}) & {m}{mark} & " + " & ".join(parts) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"Table1 <- {src}; rows={len(cells)}; B searched over {V.SEARCH} (not 4x default)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
