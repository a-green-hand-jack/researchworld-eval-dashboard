"""Appendix table: near-tie fragility per cell, from tied_retrain (analysis).

One row per (dataset, model, k) of the non-linear cells with an exact reference (LR is left out: its retrain is
deterministic, so only the background column could differ; the rows exist in tied_retrain). Per row: the number of
instances tied (tau = 0.05) and non-tied, and, for each of the two groups, the share of instances whose *exact* top-k
set differs across the retrained models and across the background draws. "--" where a group is empty.
Formatting and counting only; k = 1 uses exact_top1_flips_*, k = 3 exact_top3_flips_*.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402


def main(results_dir, out):
    tr, src = io.load(results_dir, "tied_retrain")
    tr = tr[tr.model != "LR"].copy()
    tr["mi"] = tr.model.map(style.MODEL_ORDER.index)
    lines = [r"{\setlength{\tabcolsep}{3.5pt}\begin{tabular}{@{}llcrrrrrr@{}}", r"\toprule",
             r" & & & \multicolumn{2}{c}{instances} & \multicolumn{2}{c}{differs across retrains, \%} & \multicolumn{2}{c}{differs across backgrounds, \%} \\",
             r"\cmidrule(lr){4-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}",
             r"Dataset ($d$) & Model & $k$ & tied & non-tied & tied & non-tied & tied & non-tied \\", r"\midrule"]
    prev, n = None, 0
    for (d, ds, mi, m), g in tr.groupby(["d", "dataset", "mi", "model"]):
        if prev is not None and ds != prev:
            lines.append(r"\midrule")
        prev = ds
        for k in (1, 3):
            gk = g[g.k == k]
            tied, nt = gk[gk.tied_t005], gk[~gk.tied_t005]
            cells = []
            for src_ in ("retrain", "background"):
                col = f"exact_top{k}_flips_{src_}"
                for grp in (tied, nt):
                    cells.append(f"{100 * grp[col].astype(float).mean():.0f}" if len(grp) else "--")
            lines.append(f"{style.SHORT.get(ds, ds)} ({int(d)}) & {m} & {k} & {len(tied)} & {len(nt)} & " + " & ".join(cells) + r" \\")
            n += 1
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableF <- {src}; rows={n} (LR excluded: deterministic retrain)")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
