"""Appendix datasets table: the tabular of Table `tab:data`, from results/datasets.csv (core datasets only).

Columns: d (raw attributes), records after preparation, train/test split sizes, test AUC of LR / GBT / MLP, regime at
the library-default budget (enumerated when 2^d is within it, sampled otherwise). Caption and table environment stay in
the paper.

usage: tab1_data.py RESULTS_DIR OUT_DIR   (writes OUT_DIR/tables/table1_data.tex)
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATASET_LABEL, read_results

ORDER = ["german", "employment", "pubcov", "acsincome", "gmsc", "pima"]  # sampled first, then enumerated controls


def thousands(n):
    return f"{int(n):,}".replace(",", r"\,")


def auc(x):
    return f"{x:.2f}".lstrip("0")


def main(results, out):
    t = read_results(results, "datasets.csv").set_index("dataset")
    lines = [r"\begin{tabular}{@{}lrrrrl@{}}", r"\toprule",
             r"Dataset & $d$ & Rows & Train/Test & AUC (LR/GBT/MLP) & Default regime \\", r"\midrule"]
    for ds in ORDER:
        r = t.loc[ds]
        regime = "sampled" if str(r.regime_at_default).startswith("sampled") else "enumerated"
        lines.append(f"{DATASET_LABEL[ds]} & {int(r.d)} & {thousands(r.n_rows)} & "
                     f"{thousands(r.n_train)}/{thousands(r.n_test)} & "
                     f"{auc(r.auc_lr)}/{auc(r.auc_gbt)}/{auc(r.auc_mlp)} & {regime} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    os.makedirs(os.path.join(out, "tables"), exist_ok=True)
    with open(os.path.join(out, "tables", "table1_data.tex"), "w") as f:
        f.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
