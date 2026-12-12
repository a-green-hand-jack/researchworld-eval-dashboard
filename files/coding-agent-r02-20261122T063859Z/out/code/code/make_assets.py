"""Generate every figure, table and number macro of the paper from the result files.
python -I make_assets.py   (run from /work)   ->  paper/figs/*.pdf, paper/gen/*.tex
"""
import os, json
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

R = "results"; FIG = "paper/figs"; GEN = "paper/gen"
os.makedirs(FIG, exist_ok=True); os.makedirs(GEN, exist_ok=True)
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.6,
                     "lines.linewidth": 1.2, "legend.frameon": False, "pdf.fonttype": 42, "figure.dpi": 150})
# Okabe-Ito colour-blind-safe palette, fixed per entity
COL = {"L2": "#0072B2", "Hell": "#D55E00", "Ait": "#009E73", "KL": "#CC79A7", "DirNLL": "#E69F00", "L2norm": "#56B4E9",
       "BoxBonf": "#999999", "BoxMax": "#000000", "L1": "#7F7F7F", "Linf": "#8C564B", "MahaSqrt": "#F0E442", "NominalDir": "#B22222"}
MK = {"L2": "o", "Hell": "s", "Ait": "^", "KL": "D", "DirNLL": "v", "L2norm": "P", "BoxBonf": "X", "BoxMax": "*", "L1": "<", "Linf": ">", "MahaSqrt": "h", "NominalDir": "x"}
macros = {}
DIG = dict(zip("0123456789", ["Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine"]))
def M(name, val, fmt="{:.3f}"):
    name = "".join(DIG.get(c, c) for c in name.replace("_", "").replace(".", "P"))
    macros[name] = fmt.format(val) if not isinstance(val, str) else val

# ------------------------------------------------------------------------------ theory figure (T2)
T2 = json.load(open(f"{R}/theory/theory_t2.json"))["T2"]
fig, axs = plt.subplots(1, 4, figsize=(7.0, 1.9), sharey=True)
for ax, r in zip(axs, T2):
    for m, lab in (("L2", "L2"), ("Hell", "Hell"), ("Ait_eps0", "Ait")):
        ax.plot(range(1, 6), r["sim_cov_by_bin"][m], marker=MK[lab], color=COL[lab], ms=3.5, label=f"{lab} (Monte Carlo)")
        ax.plot(range(1, 6), r["theory_cov_by_bin"][m], ls="--", color=COL[lab], lw=0.9, label=f"{lab} (theory)" if lab == "L2" else None)
    ax.axhline(0.9, color="k", lw=0.5, ls=":")
    ax.set_title(f"K={r['K']}, $\\kappa$={int(r['kappa'])}", fontsize=8); ax.set_xlabel("bin of $\\max_k\\hat y_k$")
axs[0].set_ylabel("conditional coverage"); axs[0].legend(fontsize=5.5, loc="lower left", handlelength=1.6)
fig.tight_layout(pad=0.4); fig.savefig(f"{FIG}/fig_theory.pdf"); plt.close(fig)
for r in T2:
    tag = f"K{r['K']}k{int(r['kappa'])}"
    for m in ("L2", "Hell"):
        M(f"T2maxdiff{m}{tag}", max(abs(a - b) for a, b in zip(r["sim_cov_by_bin"][m], r["theory_cov_by_bin"][m])))
    M(f"T2maxdiffAit{tag}", max(abs(a - b) for a, b in zip(r["sim_cov_by_bin"]["Ait_eps0"], r["theory_cov_by_bin"]["Ait_eps0"])))
    for m in ("L2", "Hell", "Ait_eps0"):
        s = r["sim_cov_by_bin"][m]; M(f"T2gap{m.replace('_','')}{tag}", max(abs(x - 0.9) for x in s))
    M(f"T2cvL2{tag}", r["cv_expected_sq_score"]["L2"], "{:.2f}"); M(f"T2cvAit{tag}", r["cv_expected_sq_score"]["Ait_eps0"], "{:.2f}")

# ------------------------------------------------------------------------------ T1 table
T1 = json.load(open(f"{R}/theory/theory_t1.json"))["T1"]
lines = ["\\begin{tabular}{rlrrrrrrr}", "\\toprule",
         "$n_{\\rm cal}$ & score & mean & sd & sd (Beta) & KS $p$ & flag rate & flag (theory) & s.e. \\\\", "\\midrule"]
for r in T1:
    lines.append(f"{r['n']} & {r['method']} & {r['mean_emp']:.4f} & {r['sd_emp']:.4f} & {r['sd_beta']:.4f} & {r['ks_p']:.2f} & "
                 f"{r['flag_emp']:.3f} & {r['flag_theory']:.3f} & {r['flag_se']:.3f} \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]
open(f"{GEN}/tab_t1.tex", "w").write("\n".join(lines))
for r in T1:
    if r["method"] == "L2":
        M(f"flag{r['n']}", r["flag_emp"], "{:.2f}"); M(f"flagth{r['n']}", r["flag_theory"], "{:.2f}"); M(f"sdbeta{r['n']}", r["sd_beta"], "{:.3f}")
M("T1minKSp", min(r["ks_p"] for r in T1), "{:.2f}")

# ------------------------------------------------------------------------------ CIFAR
info = json.load(open(f"{R}/cifar/cifar_info.json")); an = json.load(open(f"{R}/cifar/analysis_cifar.json"))
M("cifarAcc", info["test_acc"], "{:.3f}"); M("cifarT", info["T"], "{:.2f}"); M("cifarEce", info["ece_temp"], "{:.3f}")
M("humanZero", info["human_zero_frac"], "{:.2f}"); M("humanAgree", info["human_modal_agree"], "{:.3f}")
S = pd.read_csv(f"{R}/cifar/H10_summary.csv"); P = pd.read_csv(f"{R}/cifar/H10_paired.csv")
Hraw = pd.read_csv(f"{R}/cifar/cifarH_results.csv")
sel = S[(S.pred == "temp") & (S.ncal == 2000)].set_index("method")
order = ["L2", "L1", "Linf", "Hell", "Ait", "KL", "DirNLL", "MahaSqrt", "BoxMax", "BoxBonf", "L2norm", "NominalDir"]
sd_cov = Hraw[(Hraw.pred == "temp") & (Hraw.ncal == 2000)].groupby("method")["cov"].std()
lines = ["\\begin{tabular}{lrrrrrrrr}", "\\toprule", "score & cov. & sd & mms & bin 1 & bin 3 & bin 5 & gap $D$ \\\\", "\\midrule"]
for m in order:
    r = sel.loc[m]
    lines.append(f"{m} & {r['cov']:.3f} & {sd_cov[m]:.3f} & {r['mms']:.3f} & {r['bin0']:.3f} & {r['bin2']:.3f} & {r['bin4']:.3f} & {r['D']:.3f} \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]
open(f"{GEN}/tab_cifarH.tex", "w").write("\n".join(lines).replace("& & ", "& "))
for m in ("L2", "Hell", "Ait", "KL", "L2norm", "NominalDir", "BoxBonf", "BoxMax"):
    M(f"cH{m}D", sel.loc[m, "D"]); M(f"cH{m}mms", sel.loc[m, "mms"]); M(f"cH{m}cov", sel.loc[m, "cov"])
    M(f"cH{m}bin0", sel.loc[m, "bin0"]); M(f"cH{m}bin4", sel.loc[m, "bin4"])
for pr in P[(P.pred == "temp") & (P.ncal == 2000)].itertuples():
    k = f"cP{pr.a}{pr.b}"; M(k, pr.diff, "{:.3f}"); M(k + "lo", pr.lo, "{:.3f}"); M(k + "hi", pr.hi, "{:.3f}")
M("cifarValPass", an["H10_validity"]["pass_rate"], "{:.2f}"); M("cifarValN", an["H10_validity"]["n"], "{:d}")
# figure: bin coverage + gap-vs-size scatter
fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.3), gridspec_kw=dict(width_ratios=[1.0, 1.15]))
ax = axs[0]
for m in ("L2", "Hell", "Ait", "KL", "L2norm", "BoxBonf", "NominalDir"):
    r = sel.loc[m]; ax.plot(range(1, 6), [r[f"bin{b}"] for b in range(5)], marker=MK[m], ms=3.5, color=COL[m], label=m)
ax.axhline(0.9, color="k", lw=0.5, ls=":"); ax.set_xlabel("bin of $\\max_k\\hat y_k$ (1 = least confident)"); ax.set_ylabel("coverage"); ax.legend(fontsize=6, ncol=2, loc="lower right")
ax.set_title("(a) CIFAR-10H, $n_{\\rm cal}$=2000", fontsize=8)
ax = axs[1]
for m in order:
    r = sel.loc[m]; ax.scatter(r["mms"], r["D"], marker=MK[m], color=COL[m], s=22, zorder=3)
    ax.annotate(m, (r["mms"], r["D"]), fontsize=6, xytext=(3, 2), textcoords="offset points")
ax.set_xlabel("marginal-mass size (mms)"); ax.set_ylabel("worst-slice gap $D$"); ax.set_title("(b) conditional coverage vs. size", fontsize=8)
fig.tight_layout(pad=0.4); fig.savefig(f"{FIG}/fig_cifar.pdf"); plt.close(fig)
# Exp D table
Dg = pd.read_csv(f"{R}/cifar/H12_labels_summary.csv"); Dt = Dg[Dg.pred == "temp"].set_index("method")
lines = ["\\begin{tabular}{lrrrrr}", "\\toprule", "set rule & cov. & mean size & empty & min class cov. & same as LAC \\\\", "\\midrule"]
for m in ["LAC", "APS", "RAPS", "L1", "Linf", "Hell", "KL", "L2", "Ait"]:
    r = Dt.loc[m]; lines.append(f"{m} & {r['cov']:.3f} & {r['size']:.3f} & {r['empty']:.3f} & {r['min_class_cov']:.3f} & {r['same_as_LAC']:.3f} \\\\")
lines += ["\\bottomrule", "\\end{tabular}"]; open(f"{GEN}/tab_labels.tex", "w").write("\n".join(lines))
for m in ("LAC", "APS", "RAPS", "L2", "Ait", "KL"):
    M(f"cD{m}size", Dt.loc[m, "size"]); M(f"cD{m}same", Dt.loc[m, "same_as_LAC"], "{:.3f}"); M(f"cD{m}mincls", Dt.loc[m, "min_class_cov"]); M(f"cD{m}D", Dt.loc[m, "D"])

# ------------------------------------------------------------------------------ synthetic (if available)
if os.path.exists(f"{R}/sim/analysis.json"):
    exec(open("code/make_assets_sim.py").read())

with open(f"{GEN}/numbers.tex", "w") as f:
    for k, v in sorted(macros.items()):
        f.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")
print(len(macros), "macros written")
