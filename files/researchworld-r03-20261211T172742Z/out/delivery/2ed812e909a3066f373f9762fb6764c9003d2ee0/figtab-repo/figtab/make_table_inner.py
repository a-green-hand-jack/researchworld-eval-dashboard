"""Table B: the training-side rule for k*, both matrices. Prediction k_hat (from the training side's own reveal curve, with its
5-95% group-bootstrap interval) beside the held-out empirical k* (with its 90% interval) and the signed difference in grid steps.

usage: python3 -m figtab.make_table_inner RESULTS_DIR OUT_DIR     (repo root as cwd)
Reads RESULTS_DIR/inner_kstar.csv (MTEB: G, T, S) and RESULTS_DIR/olb/inner_kstar.csv (Open LLM: G, S); none of the numbers is typed here.
Writes tab2c_inner.tex (main text: delta_floor, 2 delta_floor, 0.5, 1, 2 points) and tabB_inner_full.tex (appendix: every margin of the files).
A dagger on k* marks an empirical value outside the prediction's interval [k_hat_lo, k_hat_hi] (column k_emp_in_hat_ci).
"""
import sys, pathlib
import pandas as pd
from figtab import provenance

res = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
HEAD = "\\begingroup\\scriptsize\\setlength{\\tabcolsep}{2.5pt}\n"
TAIL = "\\endgroup\n"
NEVER = 9999
MAIN = ["delta_floor", "2delta_floor", "eps_0.5", "eps_1.0", "eps_2.0"]
LAB = {"delta_floor": "$\\delta_{\\text{floor}}$", "2delta_floor": "$2\\delta_{\\text{floor}}$"}
for e in (0.25, 0.5, 1.0, 1.5, 2.0, 3.0): LAB[f"eps_{e}"] = f"{e:g}\\,pt"
FULL = ["delta_floor", "2delta_floor", "eps_0.25", "eps_0.5", "eps_1.0", "eps_1.5", "eps_2.0", "eps_3.0"]
mt = pd.read_csv(res / "inner_kstar.csv"); ol = pd.read_csv(res / "olb/inner_kstar.csv")


def kk(x): return "$>$" + KMAX if x >= NEVER else f"{int(round(x))}"


def ci(v, lo, hi):
    if lo == hi: return kk(v)
    return f"{kk(v)} [{kk(lo)}, {kk(hi)}]"


def cells(r):
    dag = "" if bool(r.k_emp_in_hat_ci) else "$^\\dagger$"
    diff = "--" if pd.isna(r.grid_steps_hat_minus_emp) else (f"{int(r.grid_steps_hat_minus_emp):+d}".replace("-", "$-$").replace("+0", "0"))
    return [ci(r.k_hat, r.k_hat_lo, r.k_hat_hi), ci(r.k_emp, r.k_emp_lo, r.k_emp_hi) + dag, diff]


def panel(df, splits, eps, kmax, title):
    global KMAX
    KMAX = str(kmax)
    nc = 3 * len(splits)
    L = [f"\\multicolumn{{{1 + nc}}}{{@{{}}l}}{{\\textit{{{title}}}}} \\\\\n"]
    L.append(" & " + " & ".join(f"\\multicolumn{{3}}{{c}}{{{s}}}" for s in splits) + " \\\\\n")
    L.append("".join(f"\\cmidrule(lr){{{2 + 3 * i}-{4 + 3 * i}}}" for i in range(len(splits))) + "\n")
    L.append("$\\epsilon$ & " + " & ".join("$\\hat k$ & $k^*$ & $\\Delta$" for _ in splits) + " \\\\\\midrule\n")
    for e in eps:
        row = [LAB[e]]
        for s in splits:
            row += cells(df[(df.split == s) & (df.epsilon_name == e)].iloc[0])
        L.append(" & ".join(row) + " \\\\\n")
    return "".join(L)


SPL_M = {"G": "G: held-out groups", "T": "T: newest models", "S": "S: strongest quarter"}
SPL_O = {"G": "G: held-out families", "S": "S: strongest quarter"}


def build(eps):
    n = lambda df, s: int(df[df.split == s].n_train_side_models.iloc[0])
    cols_m = ["G", "T", "S"]; cols_o = ["G", "S"]
    def sub(df, spl, names): return [names[s] for s in spl]
    tm = panel(mt, cols_m, eps, 109, "MTEB (grid $k \\in \\{1,2,3,5,8,12,20,32,50,80,109\\}$); post hoc")
    to = panel(ol, cols_o, eps, 13, "Open LLM Leaderboard (grid $k \\in \\{1,2,3,5,8,13\\}$); pre-registered")
    tm = tm.replace("\\multicolumn{3}{c}{G}", f"\\multicolumn{{3}}{{c}}{{{SPL_M['G']}}}").replace("\\multicolumn{3}{c}{T}", f"\\multicolumn{{3}}{{c}}{{{SPL_M['T']}}}").replace("\\multicolumn{3}{c}{S}", f"\\multicolumn{{3}}{{c}}{{{SPL_M['S']}}}")
    to = to.replace("\\multicolumn{3}{c}{G}", f"\\multicolumn{{3}}{{c}}{{{SPL_O['G']}}}").replace("\\multicolumn{3}{c}{S}", f"\\multicolumn{{3}}{{c}}{{{SPL_O['S']}}}")
    # the two panels share one tabular: pad the narrower panel to the wider one's column count
    to = to.replace("\\multicolumn{7}{@{}l}", "\\multicolumn{10}{@{}l}")
    return (HEAD + "\\begin{tabular}{@{}l " + "ccr " * 3 + "@{}}\\toprule\n" + tm + "\\midrule\n" + to + "\\bottomrule\\end{tabular}\n" + TAIL)


(out / "tab2c_inner.tex").write_text(build(MAIN))
(out / "tabB_inner_full.tex").write_text(build(FULL))
inputs = [res / "inner_kstar.csv", res / "olb/inner_kstar.csv"]
meta = {"script": "figtab/make_table_inner.py",
        "columns": "k_hat with [k_hat_lo, k_hat_hi] (5th-95th percentile of a group bootstrap over training groups); k* = k_emp with [k_emp_lo, k_emp_hi] (held-out models, 90% group bootstrap); Delta = grid_steps_hat_minus_emp (k_hat minus k*, in grid steps; -- = k* not reached on the grid); dagger = k_emp_in_hat_ci False",
        "margins": "delta_floor = 0.25 x the split's floor (epsilon in inner_kstar.csv, 1.06-1.17 points MTEB, 1.20 points OLB), 2delta_floor twice that; eps_x = x raw points",
        "mteb_status": "post hoc (Deviation 4a)", "olb_status": "pre-registered, confirmatory (Addendum 2)",
        "train_side_models": {"mteb": {s: int(mt[mt.split == s].n_train_side_models.iloc[0]) for s in ("G", "T", "S")},
                              "olb": {s: int(ol[ol.split == s].n_train_side_models.iloc[0]) for s in ("G", "S")}},
        "note": "on G the training side and the held-out side are folds of one population (group-held-out outer folds); on T and S the held-out set is a shifted population"}
provenance.write(out / "tab2c_inner.tex", inputs, {**meta, "margins_shown": MAIN}, root=res)
provenance.write(out / "tabB_inner_full.tex", inputs, {**meta, "margins_shown": FULL}, root=res)
