"""LaTeX tables from results. Writes paper/tables/*.tex"""
import numpy as np, pandas as pd
R = "/work/results/"; T = "/work/paper/tables/"
S = pd.read_csv(R + "main/summary.csv", keep_default_na=False)
SP = pd.read_csv(R + "main/split_level.csv", keep_default_na=False)
LAB = {"random-mean": "Random subset, mean (reference)", "strat-mean": "Difficulty-stratified, mean",
       "anchor-wmean": "Anchor points, weighted mean", "anchor-irt": "Anchor points + IRT", "anchor-mix": "Anchors + IRT mix (tinyB.-style)",
       "info-irt": "Top-information items + IRT", "random-irt": "Random + IRT (MAP)", "strat-irt": "Stratified + IRT (MAP)",
       "random-ridge": "Random + ridge score regression",
       "random-cvdiff": "Random + CV-IRT ($b{=}1$)", "random-cvreg": "Random + CV-IRT ($\\hat b$)", "random-cvshrink": "Random + CV-IRT-shrink",
       "strat-cvdiff": "Stratified + CV-IRT ($b{=}1$)", "strat-cvreg": "Stratified + CV-IRT ($\\hat b$)", "strat-cvshrink": "Stratified + CV-IRT-shrink",
       "anchor-cvdiff": "Anchors + CV-IRT ($b{=}1$)", "anchor-cvreg": "Anchors + CV-IRT ($\\hat b$)"}
MAIN = ["random-mean", "strat-mean", "anchor-wmean", "anchor-mix", "info-irt", "random-irt", "random-ridge",
        "random-cvdiff", "random-cvreg", "random-cvshrink", "strat-cvreg", "strat-cvshrink"]
SCH = [("rand", "IID models"), ("org", "Org.\\ held out"), ("top", "Frontier targets")]
fm = lambda x: f"{x:.2f}"
sg = lambda x: f"{x:+.2f}".replace("-", "$-$")

def cell(r):
    return f"{r.ratio:.2f} [{np.exp(r.logratio_lo):.2f}, {np.exp(r.logratio_hi):.2f}]"

def main_table(n, fn):
    L = ["\\begin{tabular}{@{}l" + "rr" * 3 + "@{}}", "\\toprule",
         " & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{t}}}" for _, t in SCH) + " \\\\",
         "Method & " + " & ".join("MAE ratio [95\\% CI] & $\\Delta\\rho$" for _ in SCH) + " \\\\", "\\midrule"]
    for m in MAIN:
        row = [LAB[m]]
        for sch, _ in SCH:
            r = S[(S.scheme == sch) & (S.method == m) & (S.n == n)].iloc[0]
            if m == "random-mean": row += [f"{r.mae:.1f} pts", "0"]
            else: row += [cell(r), sg(r.drho)]
        L.append(" & ".join(row) + " \\\\")
        if m in ("random-mean", "info-irt", "random-ridge"): L.append("\\midrule")
    L += ["\\bottomrule", "\\end{tabular}"]
    open(T + fn, "w").write("\n".join(L) + "\n")

main_table(50, "main_n50.tex")
# all n, all methods: ratio only (appendix), one table per scheme
for sch, title in SCH:
    ms = [m for m in LAB if m != "random-mean"]
    L = ["\\begin{tabular}{@{}lccccc@{}}", "\\toprule", "Method & $n{=}10$ & 25 & 50 & 100 & 200 \\\\", "\\midrule"]
    for m in ms:
        row = [LAB[m]]
        for n in [10, 25, 50, 100, 200]:
            r = S[(S.scheme == sch) & (S.method == m) & (S.n == n)].iloc[0]
            row.append(f"{r.ratio:.2f} [{np.exp(r.logratio_lo):.2f}, {np.exp(r.logratio_hi):.2f}]")
        L.append(" & ".join(row) + " \\\\")
    L += ["\\bottomrule", "\\end{tabular}"]
    open(T + f"all_n_{sch}.tex", "w").write("\n".join(L) + "\n")
# Spearman delta by n (appendix): key methods
KEY = ["strat-mean", "anchor-mix", "random-irt", "random-ridge", "random-cvreg", "random-cvshrink"]
L = ["\\begin{tabular}{@{}ll" + "r" * 5 + "@{}}", "\\toprule", "Split & Method & $n{=}10$ & 25 & 50 & 100 & 200 \\\\", "\\midrule"]
for sch, title in SCH:
    for m in KEY:
        row = [title if m == KEY[0] else "", LAB[m]]
        for n in [10, 25, 50, 100, 200]:
            r = S[(S.scheme == sch) & (S.method == m) & (S.n == n)].iloc[0]
            row.append(f"{sg(r.drho)} [{sg(r.drho_lo)}, {sg(r.drho_hi)}]")
        L.append(" & ".join(row) + " \\\\")
    L.append("\\midrule")
L[-1] = "\\bottomrule"; L.append("\\end{tabular}")
open(T + "drho_by_n.tex", "w").write("\n".join(L) + "\n")
# per-benchmark ratio at n=50 for key methods, rand and top
sp = SP[SP.n == 50]
ref = sp[sp.method == "random-mean"].set_index(["bench", "scheme", "split"]).mae
BEN = ["arc_challenge", "bbh", "gpqa", "ifeval", "mmlu_pro", "musr", "openllm_math", "commonsense", "gsm", "legalbench", "math", "med_qa", "mmlu"]
KB = ["strat-mean", "random-irt", "random-cvreg", "random-cvshrink"]
L = ["\\begin{tabular}{@{}l" + "r" * 5 + "|" + "r" * 4 + "@{}}", "\\toprule",
     " & \\multicolumn{5}{c}{IID models} & \\multicolumn{4}{c}{Frontier targets} \\\\",
     "Benchmark & mean MAE & strat & IRT & CV-reg & CV-shr & strat & IRT & CV-reg & CV-shr \\\\", "\\midrule"]
for b in BEN:
    row = [b.replace("_", "\\_")]
    row.append(f"{sp[(sp.bench==b)&(sp.scheme=='rand')&(sp.method=='random-mean')].mae.mean()*100:.1f}")
    for sch in ["rand", "top"]:
        for m in KB:
            d = sp[(sp.method == m) & (sp.scheme == sch) & (sp.bench == b)].set_index(["bench", "scheme", "split"]).mae
            row.append(f"{np.exp(np.log(d / ref.reindex(d.index)).mean()):.2f}")
    L.append(" & ".join(row) + " \\\\")
L += ["\\bottomrule", "\\end{tabular}"]
open(T + "perbench_n50.tex", "w").write("\n".join(L) + "\n")
# ablation + shift tables
import os
if os.path.exists(R + "ablate_summary.csv"):
    A = pd.read_csv(R + "ablate_summary.csv", keep_default_na=False)
    def ab_table(tags, heads, fn, n=50, methods=("random-irt", "random-ridge", "random-cvreg", "random-cvshrink")):
        L = ["\\begin{tabular}{@{}ll" + "r" * len(tags) + "@{}}", "\\toprule", "Split & Method & " + " & ".join(heads) + " \\\\", "\\midrule"]
        for sch, title in [("rand", "IID models"), ("top", "Frontier targets")]:
            for m in methods:
                row = [title if m == methods[0] else "", LAB[m]]
                for t in tags:
                    r = A[(A.tag == t) & (A.scheme == sch) & (A.method == m) & (A.n == n)].iloc[0]
                    row.append(f"{r.ratio:.2f} [{r.lo:.2f}, {r.hi:.2f}]")
                L.append(" & ".join(row) + " \\\\")
            L.append("\\midrule")
        L[-1] = "\\bottomrule"; L.append("\\end{tabular}")
        open(T + fn, "w").write("\n".join(L) + "\n")
    ab_table(["nsrc10", "nsrc25", "nsrc50", "nsrc100", "default"], ["10 src.", "25", "50", "100", "all (${\\approx}$60--320)"], "abl_nsrc.tex")
    ab_table(["d1", "default", "d5"], ["$d{=}1$", "$d{=}2$ (main)", "$d{=}5$"], "abl_d.tex")
    ab_table(["lamt0.01", "lamt0.03", "default", "lamt1", "lamt3"], ["$\\lambda_t{=}0.01$", "0.03", "0.1 (main)", "1", "3"], "abl_lamt.tex")
if os.path.exists(R + "shift_summary.csv"):
    A = pd.read_csv(R + "shift_summary.csv", keep_default_na=False)
    order = [("bottom25", "Bottom 25\\%"), ("rand", "Random 25\\%"), ("top10", "Top 10\\%"), ("top", "Top 25\\%"), ("top50", "Top 50\\%")]
    ms = ["strat-mean", "anchor-mix", "random-irt", "random-ridge", "random-cvreg", "random-cvshrink"]
    for n in [25, 100]:
        L = ["\\begin{tabular}{@{}l" + "r" * len(order) + "@{}}", "\\toprule", "Target set & " + " & ".join(t for _, t in order) + " \\\\"]
        gaps = ["Mean $|$acc.\\ $-$ mean source acc.$|$ (pts)"] + [f"{A[(A.scheme==s)].gap.iloc[0]:.1f}" for s, _ in order]
        L += ["\\midrule", " & ".join(gaps) + " \\\\", "\\midrule"]
        for m in ms:
            row = [LAB[m]]
            for s, _ in order:
                r = A[(A.scheme == s) & (A.method == m) & (A.n == n)].iloc[0]
                row.append(f"{r.ratio:.2f} [{r.lo:.2f}, {r.hi:.2f}]")
            L.append(" & ".join(row) + " \\\\")
        L += ["\\bottomrule", "\\end{tabular}"]
        open(T + f"shift_n{n}.tex", "w").write("\n".join(L) + "\n")
print("tables written")

# ---- dataset table (appendix) and dedup counts
import sys
sys.path.insert(0, "/work/code")
import bp
L = ["\\begin{tabular}{@{}llrrrrr@{}}", "\\toprule", "Benchmark & Source & Models (raw) & Removed dup. & Models used & Items $N$ & Acc.\\ range \\\\", "\\midrule"]
dd = {}
for b in bp.BENCHES:
    raw = np.asarray(__import__("joblib").load(bp.DATA + b + ".jbl")).shape
    Y, names, nrem = bp.load_bench(b)
    acc = Y.mean(1)
    L.append(f"{b.replace('_', chr(92) + '_')} & {'Open LLM LB' if b in bp.OPENLLM else 'HELM'} & {raw[0]} & {nrem} & {Y.shape[0]} & {Y.shape[1]} & {acc.min():.2f}--{acc.max():.2f} \\\\")
    dd[b] = (raw[0], nrem, Y.shape[0], Y.shape[1])
L += ["\\bottomrule", "\\end{tabular}"]
open(T + "datasets.tex", "w").write("\n".join(L) + "\n")
import json; json.dump(dd, open(R + "dataset_counts.json", "w"))

# ---- RMSE ratio and Kendall tau difference at n=50 (appendix)
L = ["\\begin{tabular}{@{}l" + "rr" * 3 + "@{}}", "\\toprule",
     " & " + " & ".join(f"\\multicolumn{{2}}{{c}}{{{t}}}" for _, t in SCH) + " \\\\",
     "Method & " + " & ".join("RMSE ratio & $\\Delta\\tau_b$" for _ in SCH) + " \\\\", "\\midrule"]
for m in MAIN[1:]:
    row = [LAB[m]]
    for sch, _ in SCH:
        r = S[(S.scheme == sch) & (S.method == m) & (S.n == 50)].iloc[0]
        row += [f"{r.ratio_rmse:.2f}", sg(r.dtau)]
    L.append(" & ".join(row) + " \\\\")
L += ["\\bottomrule", "\\end{tabular}"]
open(T + "rmse_tau_n50.tex", "w").write("\n".join(L) + "\n")
