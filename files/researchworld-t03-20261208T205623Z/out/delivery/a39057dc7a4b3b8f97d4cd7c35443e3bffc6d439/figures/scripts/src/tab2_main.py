"""Table 2 (main text): both rows per cell at the library-default budget, d >= 12 cells.

Row P = E1 with l1_reg=False at the budget the library default uses (2d+2048 coalitions); row D = the library
default as deployed (E1d, l1_reg="num_features(10)"). Columns: relative L2 between two runs, R1 (P(top-3 sets of two
runs differ), 95% CI over instances), R2 (share of runs whose top-3 differs from the reference). Dataset columns
(d, test AUC of the model) are folded in. Verdict rows come from verdicts.csv.

usage: tab2_main.py RESULTS_DIR OUT_DIR [--partial]   (--partial prints n/a for missing cells; for checking only)
"""
import os
import sys
import pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DATASET_LABEL, read_results

MODELS = [("lr", "LR", "auc_lr"), ("gbt", "GBT", "auc_gbt"), ("mlp", "MLP", "auc_mlp")]
DAG = r"$^\dagger$"
MIN_N = 10  # cells with fewer pool instances are printed but not judged (dagger on n)
DATASETS = ["german", "employment", "pubcov"]


def f3(x):
    return f"{x:.3f}"


def cell_row(c, ds, m):
    """(row P values, row D values) for one dataset x model, or None when a part is missing."""
    s = c[(c.dataset == ds) & (c.model == m) & (c.stratum == "pool")]
    d_row = s[s.est == "E1d"]
    if d_row.empty:
        return None
    d_row = d_row.iloc[0]
    p_row = s[(s.est == "E1") & (s.n_coal == d_row.n_coal)]
    if p_row.empty:
        return None
    return p_row.iloc[0], d_row


def fmt_r1(r):
    s = f"{f3(r.q3)} ({r.q3_lo:.2f}--{r.q3_hi:.2f})"
    # fewer than MIN_N instances: the interval is not a judgement, so no bold
    return r"\textbf{" + s + "}" if bool(r.reliable3) and r.n_inst >= MIN_N else s


def build(results_dir, partial=False):
    c = read_results(results_dir, "cell_metrics.csv")
    ds_tab = read_results(results_dir, "datasets.csv").set_index("dataset")
    ver = read_results(results_dir, "verdicts.csv").set_index("est")
    lines = [r"\begin{tabular}{@{}llrrrrrrrr@{}}", r"\toprule",
             r" & & & & \multicolumn{3}{c}{Row P ($\ell_1$ off)} & \multicolumn{3}{c}{Row D (as deployed)} \\",
             r"\cmidrule(lr){5-7}\cmidrule(l){8-10}",
             r"Dataset ($d$) & Model & AUC & $n$ & $\Delta_{\ell_2}$ & R1 & R2 & $\Delta_{\ell_2}$ & R1 & R2 \\", r"\midrule"]
    n_inst = set()
    for di, ds in enumerate(DATASETS):
        first = True
        for m, label, auc in MODELS:
            both = cell_row(c, ds, m)
            name = f"{DATASET_LABEL[ds]} ({int(ds_tab.loc[ds, 'd'])})" if first else ""
            first = False
            a = f"{ds_tab.loc[ds, auc]:.2f}"
            if both is None:
                if not partial:
                    raise ValueError(f"cell {ds}/{m} is not in cell_metrics.csv (pass --partial to mark it 'not run')")
                lines.append(f"{name} & {label} & {a} & \\multicolumn{{7}}{{c}}{{not run}} \\\\")
                continue
            p, d = both
            n_inst.add(int(p.n_inst))
            lines.append(f"{name} & {label} & {a} & {int(p.n_inst)}{DAG if p.n_inst < MIN_N else ''} & {f3(p.relL2_pair)} & {fmt_r1(p)} & {f3(p.qref3)}"
                         f" & {f3(d.relL2_pair)} & {fmt_r1(d)} & {f3(d.qref3)} \\\\")
        if di < len(DATASETS) - 1:
            lines.append(r"\addlinespace[2pt]")
    lines.append(r"\midrule")
    for est, lab in (("E1", "P"), ("E1d", "D")):
        v = ver.loc[est]
        lines.append(rf"\multicolumn{{10}}{{@{{}}l}}{{Row {lab}, {int(v.n_cells)} cells: H1a {v.H1a}; H1b {v.H1b} "
                     rf"({int(v.n_reliable_k3)}/{int(v.n_cells)} reliable at $k{{=}}3$)}} \\")
    lines += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(lines) + "\n", n_inst


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    partial = "--partial" in sys.argv
    results_dir, out_dir = args[:2]
    tex, n_inst = build(results_dir, partial)
    os.makedirs(os.path.join(out_dir, "tables"), exist_ok=True)
    path = os.path.join(out_dir, "tables", "table2_main.tex")
    with open(path, "w") as fh:
        fh.write(tex)
    print("wrote", path, "n_inst per cell:", sorted(n_inst))


if __name__ == "__main__":
    main()
