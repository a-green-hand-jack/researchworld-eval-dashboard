"""Writes LaTeX tables to paper/tab_*.tex from results/tables/*.csv (and results for E4 if present)."""
import os
import numpy as np, pandas as pd
from common import load, RES
TAB = os.path.join(RES, "tables"); PAP = os.path.join(RES, "..", "paper")

def f(x, nd=2):
    if x is None or (isinstance(x, float) and not np.isfinite(x)): return "--"
    s = f"{x:.{nd}f}"
    return s.replace("-", "$-$")

def ci(est, lo, hi, nd=2): return f"{f(est, nd)} [{f(lo, nd)}, {f(hi, nd)}]"

# ---------------- Table: E1 cells at selected fractions
cells = pd.read_csv(os.path.join(TAB, "e1_cells.csv"))
rows = []
for fr in [0.4, 0.5, 0.7]:
    for d in [8, 16, 24, 32, 64, 128, 256]:
        c = cells[(np.isclose(cells.frac, fr)) & (cells.d == d)].iloc[0]
        tt = f"{c.Ttrain_med:.0f}" if np.isfinite(c.Ttrain_med) else "--"
        tv = f"{c.Tval_med:.0f}" if np.isfinite(c.Tval_med) else "--"
        rows.append(f"{fr:.1f} & {d} & {int(c.N):,} & {int(c.n_fit)}/{int(c.runs)} & {int(c.n_gen)}/{int(c.runs)} & {tt} & {tv} & {f(c.rho_med)} \\\\".replace(",", "\\,"))
    rows.append("\\midrule")
rows = rows[:-1]
open(os.path.join(PAP, "tab_e1_cells.tex"), "w").write(
    "\\begin{tabular}{rrrrrrrr}\n\\toprule\n$f$ & $d$ & $N$ & fit & gen. & med.\\ $T_\\text{train}$ & med.\\ $T_\\text{val}$ & med.\\ $\\rho$ \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: E1 slopes by data fraction
sl = pd.read_csv(os.path.join(TAB, "e1_slopes.csv")); sl = sl[sl.rule == "all-generalizing widths"]
pair = pd.read_csv(os.path.join(TAB, "e1_paired_slopes.csv"))
rows = []
for _, r in sl.iterrows():
    if r.n_widths < 3: continue
    rows.append(f"{r.frac:.2f} & {int(r.n_widths)} & {ci(r.Ttrain_slope, r.Ttrain_lo, r.Ttrain_hi)} & {ci(r.Tval_slope, r.Tval_lo, r.Tval_hi)} & {ci(r.rho_slope, r.rho_lo, r.rho_hi)} \\\\")
open(os.path.join(PAP, "tab_e1_slopes.tex"), "w").write(
    "\\begin{tabular}{rrccc}\n\\toprule\n$f$ & \\#widths & $T_\\text{train}$ slope & $T_\\text{val}$ slope & $\\rho$ slope \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
RESP = {"T_train": "$T_\\text{train}$", "T_val": "$T_\\text{val}$", "rho": "$\\rho$"}
rows = [f"{r.frac if isinstance(r.frac, str) else format(float(r.frac), '.1f')} & {RESP[r.response]} & {ci(r.mean_slope, r.lo, r.hi)} & {int(r.n_splits)} \\\\" for _, r in pair.iterrows()]
open(os.path.join(PAP, "tab_e1_paired.tex"), "w").write(
    "\\begin{tabular}{llcr}\n\\toprule\n$f$ & response & mean per-split slope [95\\% $t$-CI] & \\#splits \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: E2 regression
reg = pd.read_csv(os.path.join(TAB, "e2_regression.csv"))
rows = []
regd = pd.read_csv(os.path.join(TAB, "e2_regression_delay.csv"))
reg = pd.concat([reg, regd.assign(response="delay")])
for resp, nm in [("T_train", "$\\log T_\\text{train}$"), ("T_val", "$\\log T_\\text{val}$"), ("delay", "$\\log(T_\\text{val}-T_\\text{train})$"), ("rho", "$\\rho$")]:
    g = reg[reg.response == resp].set_index("coef")
    rows.append(f"{nm} & {int(g.n_runs.iloc[0])} & " + " & ".join(ci(g.loc[k, "est"], g.loc[k, "lo"], g.loc[k, "hi"]) for k in ["lr", "wd", "d"]) + " \\\\")
open(os.path.join(PAP, "tab_e2_reg.tex"), "w").write(
    "\\begin{tabular}{lrccc}\n\\toprule\nresponse & runs & $\\log\\eta$ & $\\log\\lambda$ & $\\log d$ \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: E2 scaling variants
sv = pd.read_csv(os.path.join(TAB, "e2_scaling.csv"))
rows = []
names = {"const": "$\\eta=10^{-3},\\lambda=1$", "lr/d": "$\\eta=10^{-3}\\frac{64}{d},\\lambda=1$", "lr/d, wd*d": "$\\eta=10^{-3}\\frac{64}{d},\\lambda=\\frac{d}{64}$"}
for kind in ["const", "lr/d", "lr/d, wd*d"]:
    g = sv[(sv.kind == kind) & (sv.response.notna())].set_index("response")
    gd = sv[(sv.kind == kind) & (sv.response == "delay")].set_index("response").loc["delay"]
    rows.append(f"{names[kind]} & " + " & ".join(ci(g.loc[k, "slope"], g.loc[k, "lo"], g.loc[k, "hi"]) for k in ["T_train", "T_val"]) + f" & {ci(gd.slope, gd.lo, gd.hi)} & " + ci(g.loc["rho", "slope"], g.loc["rho", "lo"], g.loc["rho", "hi"]) + " \\\\")
open(os.path.join(PAP, "tab_e2_scaling.tex"), "w").write(
    "\\begin{tabular}{lcccc}\n\\toprule\nwidth scaling of $(\\eta,\\lambda)$ & $T_\\text{train}$ slope & $T_\\text{val}$ slope & $T_\\text{val}-T_\\text{train}$ & $\\rho$ slope \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: E3 fit rates (random vs true labels)
rates = pd.read_csv(os.path.join(TAB, "e3_fit_rates.csv"))
rows = []
for n in [350, 702, 1123, 1404, 1966, 2500]:
    cells_ = []
    for kind in ["random", "true"]:
        for d in [8, 12, 16, 24]:
            g = rates[(rates.kind == kind) & (rates.d == d) & (rates.n_train == n)]
            cells_.append(f"{g.fit_rate.iloc[0]:.2f}" if len(g) else "--")
    rows.append(f"{n} & " + " & ".join(cells_) + " \\\\")
open(os.path.join(PAP, "tab_e3.tex"), "w").write(
    "\\begin{tabular}{r|rrrr|rrrr}\n\\toprule\n & \\multicolumn{4}{c|}{random labels, $d=$} & \\multicolumn{4}{c}{true labels, $d=$} \\\\\n$n$ & 8 & 12 & 16 & 24 & 8 & 12 & 16 & 24 \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
print("tables written")

# ---------------- Table: E4 scope
if os.path.exists(os.path.join(TAB, "e4_summary.csv")):
    sm = pd.read_csv(os.path.join(TAB, "e4_summary.csv"))
    rows = []
    for _, r in sm.iterrows():
        w = str(r.widths).replace("[", "").replace("]", "").replace(" ", "")
        if np.isfinite(r.get("Ttrain_slope", np.nan)):
            rows.append(f"{r.cond.replace('^2', '$^2$').replace('a*b', '$ab$').replace('a-b', '$a{-}b$').replace('a$^2$+ab+b$^2$', '$a^2{+}ab{+}b^2$')} & {r.frac:.1f} & {int(r.n_gen)}/{int(r.runs)} & {w} & {ci(r.Ttrain_slope, r.Ttrain_lo, r.Ttrain_hi)} & {ci(r.Tval_slope, r.Tval_lo, r.Tval_hi)} & {ci(r.rho_slope, r.rho_lo, r.rho_hi)} \\\\")
        else:
            rows.append(f"{r.cond.replace('^2', '$^2$').replace('a*b', '$ab$').replace('a-b', '$a{-}b$').replace('a$^2$+ab+b$^2$', '$a^2{+}ab{+}b^2$')} & {r.frac:.1f} & {int(r.n_gen)}/{int(r.runs)} & {w if w else 'none'} & \\multicolumn{{3}}{{c}}{{fewer than 3 widths with all seeds generalizing}} \\\\")
    open(os.path.join(PAP, "tab_e4.tex"), "w").write(
        "\\begin{tabular}{llrlccc}\n\\toprule\ncondition & $f$ & gen. & widths used & $T_\\text{train}$ slope & $T_\\text{val}$ slope & $\\rho$ slope \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
    print("E4 table written")

# ---------------- Table: sensitivity of the pooled E1+E5 slopes to the accuracy threshold and the width range
ts = pd.read_csv(os.path.join(TAB, "e5_pooled_threshold_sensitivity.csv")); wr = pd.read_csv(os.path.join(TAB, "e5_pooled_width_range.csv"))
rows = []
RN = {"T_train": "T_train", "T_val": "T_val", "delay": "delay", "rho": "rho"}
for t_ in [0.9, 0.95, 0.99]:
    g = ts[ts.thr == t_].set_index("response")
    rows.append(f"accuracy threshold {t_:.2f}, $d=24..256$ & {int(g.n_splits_used.iloc[0])} & " + " & ".join(ci(g.loc[k, "mean_slope"], g.loc[k, "lo"], g.loc[k, "hi"]) for k in ["T_train", "T_val", "delay", "rho"]) + " \\\\")
rows.append("\\midrule")
for w, lab in [("d=32..256 (4 heads)", "$d=32..256$ (4 heads), threshold 0.99"), ("d=96..256", "$d=96..256$, threshold 0.99")]:
    g = wr[wr.widths == w].set_index("response")
    rows.append(f"{lab} & {int(g.n_splits_used.iloc[0])} & " + " & ".join(ci(g.loc[k, "mean_slope"], g.loc[k, "lo"], g.loc[k, "hi"]) for k in ["T_train", "T_val", "delay", "rho"]) + " \\\\")
open(os.path.join(PAP, "tab_thr.tex"), "w").write(
    "\\begin{tabular}{lrcccc}\n\\toprule\nvariant & splits & $T_\\text{train}$ & $T_\\text{val}$ & $T_\\text{val}-T_\\text{train}$ & $\\rho$ \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: pooled E1+E5 slopes (main text)
sl5 = pd.read_csv(os.path.join(TAB, "e5_pooled_slopes.csv"))
rows = []
for lab, nm in [("0.50", "0.5"), ("0.60", "0.6"), ("0.70", "0.7"), ("pooled", "0.5--0.7")]:
    g = sl5[sl5.frac == lab].set_index("response")
    rows.append(f"{nm} & {int(g.loc['rho', 'n_splits_used'])} & " + " & ".join(ci(g.loc[k, "mean_slope"], g.loc[k, "lo"], g.loc[k, "hi"]) for k in ["T_train", "T_val", "delay", "rho"]) + " \\\\")
open(os.path.join(PAP, "tab_e5_slopes.tex"), "w").write(
    "\\begin{tabular}{lrcccc}\n\\toprule\n$f$ & splits & $T_\\text{train}$ & $T_\\text{val}$ & $T_\\text{val}-T_\\text{train}$ & $\\rho$ \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: E3 brackets
br = pd.read_csv(os.path.join(TAB, "e3_brackets.csv"))
rows = []
for n in [702, 1123, 1404, 1966]:
    cells_ = []
    for kind in ["random", "true"]:
        b = br[(br.kind == kind) & (br.n_train == n)].iloc[0]
        lo = "0" if b.N_lo == 0 else f"{int(b.N_lo):,}".replace(",", "\\,")
        hi = "$\\infty$" if not np.isfinite(b.N_hi) else f"{int(b.N_hi):,}".replace(",", "\\,")
        cells_.append(f"({lo}, {hi}]")
    rat = pd.read_csv(os.path.join(TAB, "e3_ratio_bounds.csv")).set_index("n_train").loc[n, "ratio_min"]
    rows.append(f"{n} & {cells_[0]} & {cells_[1]} & {rat:.1f} \\\\")
open(os.path.join(PAP, "tab_e3_brackets.tex"), "w").write(
    "\\begin{tabular}{rccc}\n\\toprule\n$n$ & random-label bracket of $N$ & true-label bracket of $N$ & lower bound on ratio \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")

# ---------------- Table: E3 gate check (true-label outcome by cell, below / above random-label capacity)
gate = pd.read_csv(os.path.join(TAB, "e3_gate.csv"))
rows = []
for _, g in gate.iterrows():
    rho = f"{g.true_rho_med:.2f}" if np.isfinite(g.true_rho_med) else "--"
    tt = f"{g.true_Ttrain:.0f}" if np.isfinite(g.true_Ttrain) else "--"
    tv = f"{g.true_Tval:.0f}" if np.isfinite(g.true_Tval) else "--"
    rows.append(f"{int(g.n_train)} & {int(g.d)} & {int(g.N)} & {'below' if g.below_capacity else 'above'} & {g.rand_fit:.1f} & {g.true_fit:.2f} & {g.true_gen:.2f} & {tt} & {tv} & {rho} \\\\")
open(os.path.join(PAP, "tab_e3_gate.tex"), "w").write(
    "\\begin{tabular}{rrrlrrrrrr}\n\\toprule\n$n$ & $d$ & $N$ & vs.\\ random-label capacity & rand.\\ fit & true fit & true gen. & med.\\ $T_\\text{train}$ & med.\\ $T_\\text{val}$ & med.\\ $\\rho$ \\\\\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n")
