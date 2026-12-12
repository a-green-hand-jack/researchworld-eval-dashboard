"""Table 2b: the Open LLM Leaderboard matrix (second matrix, C7): designed vs random-k, excess over the floor, k*(eps), floor misfit.

usage: python3 -m figtab.make_table_olb RESULTS_DIR OUT_DIR     (repo root as cwd)
Every number is read from RESULTS_DIR/olb/{ct_curves,ct_contrast,ct_kstar,ct_decomposition}.csv; none is typed here.
Same scoring as Table 2 (common target set, 50 C/T splits, subset `fixed`); |T| = 12, k grid {1,2,3,5,8,13} of N = 39.
The margin read here is delta_floor (the gap-based delta prints ~0 on this matrix; PREREG Addendum 2).
"""
import sys, pathlib
import pandas as pd
from figtab import provenance

res = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
o = res / "olb"
HEAD = "\\begingroup\\scriptsize\\setlength{\\tabcolsep}{4pt}\n"
TAIL = "\\endgroup\n"
SUB = "fixed"
VERD = {"design helps": "helps", "undecided": "undecided", "random matches": "equiv.", "random better": "random better"}
cur = pd.read_csv(o / "ct_curves.csv"); con = pd.read_csv(o / "ct_contrast.csv")
ks = pd.read_csv(o / "ct_kstar.csv"); dec = pd.read_csv(o / "ct_decomposition.csv")
NAMES = {"G": "G: held-out families", "S": "S: strongest quarter"}


def f(x, d=2):
    return "--" if pd.isna(x) else f"{x:.{d}f}".replace("-", "$-$")


def kk(x): return "$>$13" if x >= 9999 else f"{int(round(x))}"


def kci(r):
    if r.k_emp >= 9999:
        return "$>$13" + ("" if r.k_emp_lo >= 9999 else f" [{kk(r.k_emp_lo)}, $>$13]")
    if r.k_emp_lo == r.k_emp_hi: return kk(r.k_emp)
    return f"{kk(r.k_emp)} [{kk(r.k_emp_lo)}, {kk(r.k_emp_hi)}]"


def kpred(r): return kk(r.k_pred) if r.k_pred_lo == r.k_pred_hi else f"{kk(r.k_pred)} [{kk(r.k_pred_lo)}, {kk(r.k_pred_hi)}]"


def sel(df, sp, **kw):
    x = df[(df.split == sp) & (df["subset"] == SUB)]
    for a, b in kw.items(): x = x[x[a] == b]
    return x


def verd(r): return VERD[r.verdict_floor]


# Table A: G and S blocks as in Table 2 (side by side does not fit at 7 pt with the T1 column)
G = {sp: sel(con, sp, rule="S6", inf="P5").set_index("k") for sp in ("G", "S")}
C0 = {sp: sel(cur, sp, method="S0+P5").set_index("k") for sp in ("G", "S")}
C6 = {sp: sel(cur, sp, method="S6+P5").set_index("k") for sp in ("G", "S")}
info = {}
for sp in ("G", "S"):
    g = G[sp]
    info[sp] = (int(g.n_models.iloc[0]), int(g.n_groups.iloc[0]), float(g.delta_floor.mean()), float(C6[sp].floor_raw.mean()))
L = [HEAD, "\\begin{tabular}{@{}r rr r l r@{}}\\toprule\n",
     "$k$ & S0 & S6 & Gain S0$-$S6 [90\\% CI] & $\\pm\\delta_{\\text{floor}}$ & T1 \\\\\n"]
NAMES = {"G": "G: held-out families", "S": "S: strongest quarter"}
for sp in ("G", "S"):
    L.append(f"\\midrule\\multicolumn{{6}}{{@{{}}l}}{{{NAMES[sp]} ({info[sp][0]:,} models, {info[sp][1]} stems; floor {info[sp][3]:.2f} points)}} \\\\\n")
    for k in sorted(G[sp].index):
        r = G[sp].loc[k]
        L.append(f"{k} & {f(C0[sp].rmse_raw[k])} & {f(C6[sp].rmse_raw[k])} & {f(r.gain_mean)} [{f(r.lo90)}, {f(r.hi90)}] & {verd(r)} & {f(r.t1_predicted_gain)} \\\\\n")
L.append("\\bottomrule\\end{tabular}\n\\medskip\n\n")
L.append("\\begin{tabular}{@{}l ll@{}}\\toprule\n")
L.append("$\\epsilon$ & G: $k^*$ [90\\% CI] / T1 & S: $k^*$ [90\\% CI] / T1 \\\\\\midrule\n")
for nm, lab in (("eps_1.0", "1 point"), ("eps_2.0", "2 points"), ("frac_0.25", "0.25 floor"), ("frac_0.5", "0.5 floor")):
    cells = []
    for sp in ("G", "S"):
        r = sel(ks, sp, epsilon_name=nm).iloc[0]
        cells.append(f"{kci(r)} / {kpred(r)}" + (f" ({r.epsilon:.2f} pt)" if nm.startswith("frac") else ""))
    L.append(f"{lab} & {cells[0]} & {cells[1]} \\\\\n")
rat = {}
for sp in ("G", "S"):
    d_ = sel(dec, sp).iloc[0]
    rat[sp] = ((d_.noise_pred + d_.noise_misfit) / d_.noise_pred, (d_.noise_pred + d_.noise_misfit_lo90) / d_.noise_pred, (d_.noise_pred + d_.noise_misfit_hi90) / d_.noise_pred)
L.append("\\midrule Floor MSE / T1 term & " + " & ".join(f"{rat[x][0]:.2f} [{rat[x][1]:.2f}, {rat[x][2]:.2f}]" for x in ("G", "S")) + " \\\\\n")
L.append("\\bottomrule\\end{tabular}\n"); L.append(TAIL)
(out / "tab2b_olb.tex").write_text("".join(L))
provenance.write(out / "tab2b_olb.tex", [o / x for x in ("ct_curves.csv", "ct_contrast.csv", "ct_kstar.csv", "ct_decomposition.csv")],
                 {"script": "figtab/make_table_olb.py", "matrix": "Open LLM Leaderboard v2 per-subtask matrix, N = 39, |T| = 12, k grid 1,2,3,5,8,13",
                  "subset": SUB, "splits": "50 shared C/T splits; G = 10 group (family-stem) folds, S = strongest quarter; no T split",
                  "margin": "delta_floor = 0.25 x floor_j (the gap-based delta prints ~0 here)",
                  "floor_misfit": "(noise_pred + noise_misfit)/noise_pred from ct_decomposition.csv, bounds from noise_misfit_lo90/hi90; k-independent"},
                 root=res)
