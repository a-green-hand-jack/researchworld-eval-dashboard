"""Appendix table: accuracy and AUC of the explained models.

Reads model_accuracy (analysis): rows `cell == main` are the one trained model per (dataset, model) that the E2 grid
explains; rows `cell == e3` are the retrained models (5 per cell, one row each) of the variance-component study.
Shown per (dataset, model): the main model's value, and mean [min, max] over the retrains with their count. All on the
held-out 30% test split (meta.json model_accuracy_note), not on the explained instances. No interval is invented.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402


def main(results_dir, out):
    ma, src = io.load(results_dir, "model_accuracy")
    main_ = ma[ma.cell == "main"].set_index(["dataset", "model"])[["acc", "auc"]]
    e3 = ma[ma.cell == "e3"].groupby(["dataset", "model"]).agg(
        acc=("acc", "mean"), acc_lo=("acc", "min"), acc_hi=("acc", "max"),
        auc=("auc", "mean"), auc_lo=("auc", "min"), auc_hi=("auc", "max"), n=("acc", "size"))
    g = main_.join(e3, rsuffix="_e3", how="outer").reset_index()
    g["d"] = g.dataset.map(style.dataset_d())
    g["mi"] = g.model.map(style.MODEL_ORDER.index)
    g = g.sort_values(["d", "dataset", "mi"])
    lines = [r"{\setlength{\tabcolsep}{3pt}\begin{tabular}{@{}llrrrrrr@{}}", r"\toprule",
             r" & & & \multicolumn{2}{c}{main model} & \multicolumn{3}{c}{retrained models: mean [min, max]} \\",
             r"\cmidrule(lr){4-5}\cmidrule(lr){6-8}",
             r"Dataset & Model & $d$ & Accuracy & AUC & $n$ & Accuracy & AUC \\", r"\midrule"]
    prev = None
    for r in g.itertuples():
        if prev is not None and r.dataset != prev:
            lines.append(r"\midrule")
        prev = r.dataset
        lines.append(f"{style.SHORT.get(r.dataset, r.dataset)} & {r.model} & {r.d} & {r.acc:.3f} & {r.auc:.3f} & {int(r.n)} & "
                     f"{r.acc_e3:.3f} [{r.acc_lo:.3f}, {r.acc_hi:.3f}] & {r.auc_e3:.3f} [{r.auc_lo:.3f}, {r.auc_hi:.3f}] " + r"\\")
    lines += [r"\bottomrule", r"\end{tabular}}"]
    Path(out).write_text("\n".join(lines) + "\n")
    print(f"TableD(model accuracy) <- {src}; rows={len(g)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
