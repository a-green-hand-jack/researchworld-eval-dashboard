"""Helpers shared by the table generators: paths, rule names and order, number formats, booktabs writer. Reads only results/summary."""
import os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SUM = os.environ.get("RESULTS_DIR", os.path.join(HERE, "..", "results")) + "/summary"
OUT = os.path.join(HERE, "..", "tables")
RULES = ["mean", "zmean", "geo", "median", "min", "plural", "borda", "copeland"]
RN = {"mean": "mean", "zmean": "$z$-mean", "geo": "geometric", "median": "median", "min": "min", "plural": "plurality", "borda": "Borda", "copeland": "Copeland"}
BN = {"helm": "HELM ($m{=}57$)", "olb_norm": "OLB-6 ($m{=}6$)", "olb_sub": "OLB-40 ($m{\\approx}40$)",
      "olb_raw": "OLB-6, raw accuracies", "olb_norm_all": "OLB-6, flagged models kept"}
NA = "--"


def num(x, d=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return NA
    s = f"{x:.{d}f}"
    return s.replace("-", "$-$")


def big(x):
    """3 significant figures for values that span orders of magnitude."""
    if x is None or not np.isfinite(x): return NA
    return f"{x:.0f}" if abs(x) >= 100 else f"{x:.1f}" if abs(x) >= 10 else f"{x:.2f}"


def ci(est, lo, hi, f=big):
    return f"{f(est)} [{f(lo)}, {f(hi)}]"


def bold(s): return f"\\textbf{{{s}}}"


def write(name, header, body, spec, size="\\footnotesize", tabcolsep=3):
    """header/body: lists of already-joined LaTeX rows (with trailing \\\\ where needed)."""
    out = [f"{{{size}\\setlength{{\\tabcolsep}}{{{tabcolsep}pt}}", f"\\begin{{tabular}}{{@{{}}{spec}@{{}}}}", "\\toprule"] + header + ["\\midrule"] + body + ["\\bottomrule", "\\end{tabular}}"]
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".tex"), "w") as f: f.write("\n".join(out) + "\n")


def block(title, ncol):
    return f"\\multicolumn{{{ncol}}}{{@{{}}l}}{{\\textit{{{title}}}}} \\\\"


def kf(x):
    """breadth (a median of integers): integer or one half."""
    if x is None or not np.isfinite(x): return NA
    return f"{x:.0f}" if abs(x - round(x)) < 1e-9 else f"{x:.1f}"
