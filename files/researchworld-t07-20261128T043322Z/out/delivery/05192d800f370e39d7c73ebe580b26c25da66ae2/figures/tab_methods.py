"""Table 3 (appendix; C4): the estimators of the study, one row per estimator id.

Input: results/methods.csv (13_tables.py: est (read as `estimator`), class, design_unbiased, uses_target_full_labels, is_oracle, note). Text only; no numbers are computed.
Column `exact`: whether the estimator is exactly design-unbiased as the file states it (yes / approx / no / srs only).
usage: python3 figures/tab_methods.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("methods.csv", rdir)


def tex(s):
    return (str(s).replace("\\", r"\textbackslash{}").replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")
            .replace("^", r"\^{}"))


lines = [r"\footnotesize", r"\setlength{\tabcolsep}{3.5pt}", r"\begin{tabular}{@{}l l c p{2.4in}@{}}", r"\toprule",
         r"Id & Class & Unbiased & Definition \\", r"\midrule"]
prev = None
for _, r in df.iterrows():
    if prev is not None and r["class"] != prev:
        lines.append(r"\addlinespace[2pt]")
    prev = r["class"]
    cls = tex(r["class"]) + (r" (target labels)" if int(r.uses_target_full_labels) else "")
    lines.append(f"\\texttt{{{tex(r.estimator)}}} & {cls} & {tex(r.design_unbiased)} & {tex(r.note)} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_methods.tex"), "w").write("\n".join(lines) + "\n")
print("wrote tab_methods.tex")
