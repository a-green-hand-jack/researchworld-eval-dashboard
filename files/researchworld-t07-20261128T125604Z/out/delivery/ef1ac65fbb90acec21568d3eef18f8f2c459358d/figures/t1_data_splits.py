"""T1: data and splits. Reads experiment-repo results/{data_summary,splits_summary,detectability}.csv.
usage: t1_data_splits.py RESULTS_DIR OUT.tex"""
import sys, pathlib
import pandas as pd, numpy as np

res, out = pathlib.Path(sys.argv[1]), sys.argv[2]
ds = pd.read_csv(res / "data_summary.csv")
sp = pd.read_csv(res / "splits_summary.csv")
det = pd.read_csv(res / "detectability.csv")      # absent -> hard error: no placeholder column

K_REF = 50
NAMES = {"arc_challenge": "ARC-Challenge", "bbh": "BBH", "gpqa": "GPQA", "ifeval": "IFEval", "mmlu_pro": "MMLU-Pro",
         "musr": "MuSR", "openllm_math": "MATH Lvl 5", "commonsense": "Commonsense", "gsm": "GSM", "legalbench": "LegalBench",
         "math": "MATH", "med_qa": "MedQA", "mmlu": "MMLU"}
OLL = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math"]
order = OLL + [b for b in ds.bench if b not in OLL]

def ntgt(b, s):
    x = sp[(sp.bench == b) & (sp.split == s)]
    return int(x.n_tgt.sum()) if len(x) else None
def per_fold(b, s):
    x = sp[(sp.bench == b) & (sp.split == s)]
    return int(round(x.n_tgt.mean())) if len(x) else None

print("detectability groups:", sorted(det.group.unique()), "columns:", list(det.columns), file=sys.stderr)
def mde(b, g):
    x = det[(det.bench == b) & (det.group == g) & (det.k == K_REF)]
    return None if x.empty else float(100 * (1 - np.exp(-x.mde_80.iloc[0])))   # smallest MSE reduction detectable at 80% power, %

def cell(v, f="{}"):
    return "--" if v is None else f.format(v)

rows = []
for b in order:
    d = ds[ds.bench == b].iloc[0]
    fam = sp[(sp.bench == b) & sp.split.str.startswith("family:")]
    rows.append([NAMES[b], f"{int(d.n):,}".replace(",", "{,}"), int(d.m), cell(per_fold(b, "random")), cell(ntgt(b, "top")),
                 cell(int(fam.n_tgt.sum()) if len(fam) else None), cell(ntgt(b, "size")),
                 cell(mde(b, "random"), "{:.0f}"), cell(mde(b, "top"), "{:.0f}")])
hdr = ["Benchmark", "$n$", "$m$", "random", "top", "family", "size", "random", "top"]
tex = ["\\begingroup\\footnotesize\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{lrrrrrrrr}", "\\toprule",
       " & & & \\multicolumn{4}{c}{targets} & \\multicolumn{2}{c}{detectable MSE cut (\\%)} \\\\",
       "\\cmidrule(lr){4-7}\\cmidrule(lr){8-9}", " & ".join(hdr) + " \\\\", "\\midrule"]
for i, r in enumerate(rows):
    if i == len(OLL): tex.append("\\midrule")
    tex.append(" & ".join(map(str, r)) + " \\\\")
tex += ["\\bottomrule", "\\end{tabular}", "\\endgroup"]
pathlib.Path(out).write_text("\n".join(tex) + "\n")
print("wrote", out, f"(detectable MSE cut = 100(1-exp(-mde_80)), k={K_REF}; random-split targets per fold)")
