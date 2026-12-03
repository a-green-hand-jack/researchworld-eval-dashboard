"""Table 1 (claim C1): share of instances whose single run is reliable (r_3 >= 0.95) at the shipped default budget,
per dataset x model, for each explainer arm at the same budget (1x = KernelSHAP's shipped default number of coalitions).
Model seed 0; 95% percentile bootstrap CI over instances (cells_cis.csv).  Output: tables/tab1_reliable.tex (tabular only).
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from data import read, need
import figstyle as fs

K = 3
ARMS = [("shapKdef", "Kernel (shipped)"), ("shapK", "Kernel, no $\\ell_1$"), ("shapP", "Permut."), ("covK", "Cov.--Lee"), ("lev", "Leverage")]
ROWS = [("german", "gbdt"), ("german", "lr"), ("german", "mlp"), ("german", "rf"), ("acspub", "gbdt"), ("acspub", "lr"), ("acspub", "mlp"),
        ("arrhythmia", "gbdt"), ("arrhythmia", "lr"), ("acs", "gbdt"), ("acs", "lr"), ("acs", "mlp")]
NAME = {"german": "German", "acspub": "ACS-pub", "arrhythmia": "Arrhythm.", "acs": "ACS"}


def cell(r):
    if r.rel05_lo == r.rel05_hi == r.rel05:   # degenerate interval (all instances alike): no CI printed
        return f"{r.rel05:.2f}"
    f = lambda v: f"{v:.2f}".lstrip("0") if v < 1 else "1"
    return f"{r.rel05:.2f} \\scriptsize({f(r.rel05_lo)}--{f(r.rel05_hi)})"


def main(out):
    ci = read("cells_cis.csv")
    need(ci, ["dataset", "d", "model", "model_seed", "explainer", "budget_mult", "k", "n_inst", "rel05", "rel05_lo", "rel05_hi", "cell"], "cells_cis")
    ci = ci[(ci.k == K) & (ci.model_seed == 0) & ~ci.cell.str.endswith("_hi") & np.isclose(ci.budget_mult, 1.0)]
    ci = ci.set_index(["dataset", "model", "explainer"]).sort_index()
    lines = ["\\begin{tabular}{@{}llr" + "c" * len(ARMS) + "@{}}", "\\toprule",
             "Data & Model & $d$ & " + " & ".join(a for _, a in ARMS) + " \\\\", "\\midrule"]
    prev = None
    for ds, m in ROWS:
        try:
            d = int(ci.loc[(ds, m)].d.iloc[0])
        except KeyError:
            continue
        cells = []
        for code, _ in ARMS:
            cells.append(cell(ci.loc[(ds, m, code)]) if (ds, m, code) in ci.index else "--")
        if prev is not None and prev != ds:
            lines.append("\\addlinespace")
        lines.append(f"{NAME[ds] if ds != prev else ''} & {fs.MODEL_LABEL[m]} & {d} & " + " & ".join(cells) + " \\\\")
        prev = ds
    lines += ["\\bottomrule", "\\end{tabular}"]
    with open(out, "w") as f:
        f.write("\\footnotesize\\setlength{\\tabcolsep}{3.5pt}\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tab1_reliable.tex")
