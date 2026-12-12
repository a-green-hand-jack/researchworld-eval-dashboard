"""Appendix table: pilot cost, median seconds per single explanation run.

Reads pilot_cost (analysis): one row per (ds, model, arm, s). Rows = dataset x model; columns = the clean
paired Kernel arm (B) at 2d, 4d, 8d, 16d coalitions, at the library-default budget and at 4x it
(d >= 12 only), then the two shipped defaults (A_K, A_P) at their own budgets. A blank is a cell with no
pilot row, never a zero.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io  # noqa: E402

COLS = ["2d", "4d", "8d", "16d", "default", "4x default", "A_K", "A_P"]


def col_of(arm, s, d):
    if arm == "A_K": return "A_K"
    if arm == "A_P": return "A_P"
    if arm != "B": return None
    for m in (2, 4, 8, 16):
        if s == m * d: return f"{m}d"
    default = min(2 * d + 2048, 2 ** d - 2)
    if s == default: return "default"
    if s == 4 * default: return "4x default"
    return None


def main(results_dir, out):
    pc, src = io.load(results_dir, "pilot_cost")
    pc = pc.copy()
    pc["col"] = [col_of(a, s, d) for a, s, d in zip(pc.arm, pc.s, pc.d)]
    pc = pc.dropna(subset=["col"])
    g = pc.groupby(["d", "ds", "model", "col"]).sec_run.median().unstack("col").reindex(columns=COLS)
    lines = [r"\begin{tabular}{@{}llr" + "r" * len(COLS) + r"@{}}", r"\toprule",
             r"Dataset & Model & $d$ & " + " & ".join(c.replace("x", r"$\times$").replace("_", r"\_") for c in COLS) + r" \\", r"\midrule"]
    prev = None
    for (d, ds, m), r in g.iterrows():
        if prev is not None and ds != prev:
            lines.append(r"\midrule")
        prev = ds
        cells = ["" if r[c] != r[c] else f"{r[c]:.3f}" for c in COLS]
        lines.append(f"{io.DATASET_NAME.get(ds, ds)} & {m.upper()} & {int(d)} & " + " & ".join(cells) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"Table(pilot cost) <- {src}; rows={len(g)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
