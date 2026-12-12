"""Appendix table: model families per benchmark (the family-holdout regime holds out whole families).

Input: results/family_table.csv (13_tables.py: benchmark, model, family; one row per model with a recovered name).
Counts rows only: models labelled, number of families, the three largest families with their model counts.
Benchmarks absent from the file have no recoverable model names (no family regime).
usage: python3 figures/tab_family.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("family_table.csv", rdir)
LABEL = {"arc_challenge": "ARC-Challenge", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "mmlu_pro": "MMLU-Pro",
         "musr": "MuSR", "openllm_math": "MATH (OpenLLM)", "commonsense": "Commonsense", "gsm": "GSM8K",
         "legalbench": "LegalBench", "math": "MATH (HELM)", "med_qa": "MedQA", "mmlu": "MMLU"}


def tex(s):
    return str(s).replace("_", r"\_").replace("&", r"\&")


lines = [r"\footnotesize", r"\begin{tabular}{@{}lrrp{2.9in}@{}}", r"\toprule",
         r"Benchmark & Models & Families & Largest families (models) \\", r"\midrule"]
for b in LABEL:
    g = df[df.benchmark == b]
    if g.empty:
        lines.append(f"{LABEL[b]} & -- & -- & no family labels (names not recovered): no family regime \\\\")
        continue
    c = g.family.value_counts()
    top = ", ".join(f"{tex(k)} ({v})" for k, v in c.head(3).items())
    lines.append(f"{LABEL[b]} & {len(g)} & {len(c)} & {top} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_family.tex"), "w").write("\n".join(lines) + "\n")
print("wrote tab_family.tex")
