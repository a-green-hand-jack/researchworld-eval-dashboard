"""Appendix table (C4): published methods and what is computed for each of them in this study.

Input: results/bundles.csv (13_tables.py: bundle, sel_est, implemented_as, is_oracle). Text only; no numbers are computed.
Each row is a re-implementation on this study's item model, not the authors' code (stated in the note under the table by `report`).
usage: python3 figures/tab_bundles.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("bundles.csv", rdir)


def tex(s):
    return (str(s).replace("\\", r"\textbackslash{}").replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")
            .replace("^", r"\^{}"))


# display names (Outline rev. 13): our anchor row is a k-means/PCA re-implementation, kinder to anchors than the reference package's k-medoids version
DISPLAY = {"anchor points (weighted accuracy)": "anchor-style, weighted accuracy (k-means/PCA)",
           "anchor points + IRT predictor": "anchor-style + IRT predictor (k-means/PCA)"}


def ident(s):
    return r"\texttt{" + r"\textbar{}\allowbreak ".join(tex(p) for p in s.split("|")) + "}"


lines = [r"\footnotesize", r"\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lll@{}}", r"\toprule",
         r"Method named in the literature & Id (design\,\textbar\,estimator) & Computed here \\", r"\midrule"]
for _, r in df.iterrows():
    if int(r.is_oracle):
        lines.append(r"\addlinespace[2pt]")
    cell = lambda w, t: f"\\parbox[t]{{{w}in}}{{\\raggedright {t}}}"   # ragged cells: no justified gaps in narrow columns
    lines.append(f"{cell(1.3, tex(DISPLAY.get(r.bundle, r.bundle)))} & {cell(1.15, ident(r.sel_est))} & {cell(2.5, tex(r.implemented_as))} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_bundles.tex"), "w").write("\n".join(lines) + "\n")
print("wrote tab_bundles.tex")
