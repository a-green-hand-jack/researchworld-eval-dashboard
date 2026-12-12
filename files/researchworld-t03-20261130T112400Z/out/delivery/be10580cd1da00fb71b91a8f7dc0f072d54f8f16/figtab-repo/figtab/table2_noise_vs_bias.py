"""Table 2 (claim C3): practitioner defaults vs clean arms, run-vs-run noise beside run-vs-truth bias.

Reads noise_bias_strict (computed by analysis): per dataset x model x arm at a named budget, the pass
share over the instances non-tied at tau = 0.05 of "all R runs give the same top-1" (noise_unanimous) and of
"all R runs give the exact top-1" (bias_unanimous). Analysis delivers these two with identical values and
intervals in every row, so one column per arm carries both and the script checks that identity instead of
printing two equal columns. This script only formats. Main table: d >= 12 only (below that the shipped
defaults enumerate exactly), arms and budgets in COLUMNS; each entry is the pass share with the lower 95%
Clopper-Pearson bound in parentheses. The full intervals, counts and R of every row are in the long form
(table2b_noise_bias_detail).
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

COLS = [("A_K", "default", "A\\_K default"), ("D", "500 (A_P stand-in)", "A\\_P stand-in"),
        ("B", "2d", "B, 2$d$"), ("B", "4d", "B, 4$d$")]


def cell(r):
    if r is None:
        return "--"
    return f"{r.noise_unanimous:.2f} ({r.noise_lo:.2f})".replace("(0.", "(.")


def main(results_dir, out):
    nb, src = io.load(results_dir, "noise_bias_strict")
    same = ((nb.bias_unanimous == nb.noise_unanimous) & (nb.bias_unanimous_lo == nb.noise_lo)
            & (nb.bias_unanimous_hi == nb.noise_hi)).all()
    if not same:
        raise ValueError("noise_bias_strict: bias_unanimous differs from noise_unanimous; Table 2 needs two columns again")
    nb = nb[nb.d >= 12]
    nb = nb.assign(mi=nb.model.map(style.MODEL_ORDER.index)).sort_values(["d", "dataset", "mi"])
    lines = [r"{\setlength{\tabcolsep}{2.5pt}\begin{tabular}{@{}ll" + "r" * len(COLS) + r"@{}}", r"\toprule",
             r"Dataset ($d$) & Model & " + " & ".join(c[2] for c in COLS) + r" \\", r"\midrule"]
    prev = None
    for (ds, d, m), g in nb.groupby(["dataset", "d", "model"], sort=False):
        if prev is not None and ds != prev:
            lines.append(r"\midrule")
        prev = ds
        cs = []
        for arm, lab, _ in COLS:
            rr = g[(g.arm == arm) & (g.budget_label == lab)]
            r = rr.iloc[0] if len(rr) else None
            cs.append(cell(r))
        lines.append(f"{style.SHORT.get(ds, ds)} ({int(d)}) & {m} & " + " & ".join(cs) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"Table2 <- {src}; d>=12 cells={nb.groupby(['dataset','model']).ngroups}; entry = pass share (lower 95% bound)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
