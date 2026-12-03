"""Table 3 (claim C5): where the shipped default's top-3 error comes from, for cells above the enumeration cut-off (d > 11).

error = share of reruns whose top-3 set differs from phi*'s. 'bias' = same error for the mean of the R reruns (sampling noise
removed); bias share = bias / total error of the shipped default. CIs: percentile bootstrap over instances (e6_decomposition.csv).
Model seed 0.  Output: tables/tab3_decomposition.tex (tabular only).
"""
import sys, os
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from data import read, need
import figstyle as fs

K = 3


def f(v):
    t = f"{v:.2f}"
    if float(t) == 0:
        return "0"
    return "1" if float(t) >= 1 else t.replace("0.", ".", 1).replace("-.", "$-$.")


def g3(v):
    t = f"{abs(v):.3f}".lstrip("0")
    return ("$-$" if v < 0 and float(t or 0) != 0 else "") + t


def ci(v, lo, hi):
    return g3(v) + f" \\scriptsize({f(lo)}--{f(hi)})"


def main(out):
    e = read("e6_decomposition.csv")
    need(e, ["cell", "dataset", "d", "model", "model_seed", "k", "n_inst", "tot_def", "tot_def_lo", "tot_def_hi", "bias_def", "tot_free", "tot_free_lo", "tot_free_hi",
             "excess", "excess_lo", "excess_hi", "bias_share", "bias_share_lo", "bias_share_hi"], "e6_decomposition")
    e = e[(e.k == K) & (e.d > 11) & (e.model_seed == 0)].copy()
    e["family"] = e.dataset.str.split("@").str[0]
    e = e.sort_values(["family", "d", "model"])
    lines = ["\\begin{tabular}{@{}llrrcccc@{}}", "\\toprule",
             "Data & Model & $d$ & $n$ & Error, shipped & Error, no $\\ell_1$ & Excess & Bias share \\\\", "\\midrule"]
    prev = None
    for r in e.itertuples():
        name = {"german": "German", "acspub": "ACS-pub", "arrhythmia": "Arrhythm."}[r.family]
        share = "--" if np.isnan(r.bias_share) else f"{f(r.bias_share)} \\scriptsize({f(r.bias_share_lo)}--{f(r.bias_share_hi)})"
        if prev is not None and prev != r.family:
            lines.append("\\addlinespace")
        lines.append(f"{name if r.family != prev else ''} & {fs.MODEL_LABEL[r.model]} & {int(r.d)} & {int(r.n_inst)} & {ci(r.tot_def, r.tot_def_lo, r.tot_def_hi)} & "
                     f"{ci(r.tot_free, r.tot_free_lo, r.tot_free_hi)} & {ci(r.excess, r.excess_lo, r.excess_hi)} & {share} \\\\")
        prev = r.family
    lines += ["\\bottomrule", "\\end{tabular}"]
    with open(out, "w") as fh:
        fh.write("\\footnotesize\\setlength{\\tabcolsep}{3.5pt}\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "tab3_decomposition.tex")
