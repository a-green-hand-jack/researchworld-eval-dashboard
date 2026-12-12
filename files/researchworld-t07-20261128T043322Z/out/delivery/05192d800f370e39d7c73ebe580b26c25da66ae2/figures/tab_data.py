"""Table 1 (claim C0): data per benchmark and the sampling-noise floor at each budget.

Reads results/data_table.csv (suite column; 00_data_table.py) and results/data_table_floors.csv (13_tables.py: models, items,
accuracy range and `floor_rmse_srs_n<n>`, the exact finite-population RMSE of the random subset mean averaged in mean square over
the models of the benchmark). The floor is read, not recomputed here.
Usage: python3 figures/tab_data.py [RESULTS_DIR] [OUT_DIR]   -> OUT_DIR/tab_data.tex
"""
import os, sys
import numpy as np, pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
res = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "results")
out = sys.argv[2] if len(sys.argv) > 2 else here
fl = pd.read_csv(os.path.join(res, "data_table_floors.csv"))
suite = pd.read_csv(os.path.join(res, "data_table.csv"))[["benchmark", "suite"]]
df = fl.merge(suite, on="benchmark", how="left")
LABEL = {"arc_challenge": "ARC-Challenge", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "mmlu_pro": "MMLU-Pro",
         "musr": "MuSR", "openllm_math": "MATH (OpenLLM)", "commonsense": "Commonsense", "gsm": "GSM8K",
         "legalbench": "LegalBench", "math": "MATH (HELM)", "med_qa": "MedQA", "mmlu": "MMLU"}
NS = (50, 200)

def row(r):
    cells = [LABEL[r.benchmark], f"{int(r.models)}", f"{int(r['items']):,}".replace(",", "{,}"),
             f"{r.acc_median:.2f} [{r.acc_min:.2f}, {r.acc_max:.2f}]"]
    for n in NS:
        cells.append("--" if not np.isfinite(r[f"floor_rmse_srs_n{n}"]) else f"{100 * r[f'floor_rmse_srs_n{n}']:.1f}")
    return " & ".join(cells) + r" \\"

lines = [r"\footnotesize", r"\begin{tabular}{@{}lrrcrr@{}}", r"\toprule",
         r"Benchmark & Models & Items $N$ & Accuracy median [min, max] & \multicolumn{2}{c}{Floor RMSE (pts) at $n=$} \\",
         r"\cmidrule(l){5-6}", r" & & & & 50 & 200 \\", r"\midrule"]
for suite, title in (("OpenLLM", "Open LLM Leaderboard"), ("HELM", "HELM")):
    lines.append(r"\multicolumn{6}{@{}l}{\emph{" + title + r"}} \\")
    lines += [row(r) for _, r in df[df.suite == suite].iterrows()]
lines += [r"\bottomrule", r"\end{tabular}"]
open(os.path.join(out, "tab_data.tex"), "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
