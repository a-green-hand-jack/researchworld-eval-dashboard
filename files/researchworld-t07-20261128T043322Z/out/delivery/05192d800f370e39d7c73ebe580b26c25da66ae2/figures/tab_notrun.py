"""Appendix table: cells of the pre-specified grid that were not run, and why (the paper lists them; nothing is dropped silently).

Input: results/cells_not_run.csv (13_tables.py: benchmark, regime, split_id, n, [sel], reason). Counts rows only: budgets above the cap max(10, N/4)
one line per benchmark; every other reason one line per (reason, regime) with the budgets, number of cells and the benchmarks affected.
usage: python3 figures/tab_notrun.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("cells_not_run.csv", rdir)
LABEL = {"arc_challenge": "ARC-C", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "mmlu_pro": "MMLU-Pro",
         "musr": "MuSR", "openllm_math": "MATH-O", "commonsense": "Commonsense", "gsm": "GSM8K",
         "legalbench": "LegalBench", "math": "MATH-H", "med_qa": "MedQA", "mmlu": "MMLU"}
if "selection" not in df:
    df["selection"] = ""
df["selection"] = df.selection.fillna("")
import re
CAP = re.compile(r"n > max\(10, N/4\) = (\d+)")
cap = df[df.reason.str.match(CAP)].copy()
cap["cap"] = cap.reason.str.extract(CAP)[0].astype(int)
other = df[~df.reason.str.match(CAP)]
allb = sorted(set(df.benchmark))
lines = [r"\footnotesize", r"\begin{tabular}{@{}lrl@{}}", r"\toprule",
         r"Benchmark & Largest budget run, $\max(10, N/4)$ & Budgets not run \\", r"\midrule"]
if df.empty:
    lines = [r"\footnotesize", r"\begin{tabular}{@{}l@{}}", r"\toprule", r"no cell of the grid was left out \\"]
else:
    for b, g in cap.groupby("benchmark"):   # a budget above N/4 is not run (cells over all regimes counted once per budget)
        lines.append(f"{LABEL.get(b, b)} & {int(g.cap.iloc[0])} & {', '.join(str(int(x)) for x in sorted(set(g.n)))} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", "", r"\medskip", "", r"\noindent\footnotesize", r"\begin{tabular}{@{}p{2.0in}llrl@{}}", r"\toprule",
              r"Reason & Regime & $n$ & Cells & Benchmarks \\", r"\midrule"]
    for (reason, regime), g in other.groupby(["reason", "regime"], sort=True):
        bs = sorted(set(g.benchmark))
        who = f"all {len(bs)}" if bs == allb else (f"all but {', '.join(LABEL.get(x, x) for x in allb if x not in bs)}" if len(bs) >= len(allb) - 2 and len(bs) >= 10 else ", ".join(LABEL.get(x, x) for x in bs))
        ns = "all" if (g.n == -1).all() else ", ".join(str(int(x)) for x in sorted(set(g.n)))
        lines.append(f"{reason.replace('_', chr(92) + '_').replace('>', '$>$')} & {regime} & {ns} & {len(g)} & {who} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_notrun.tex"), "w").write("\n".join(lines) + "\n")
print("wrote tab_notrun.tex")
