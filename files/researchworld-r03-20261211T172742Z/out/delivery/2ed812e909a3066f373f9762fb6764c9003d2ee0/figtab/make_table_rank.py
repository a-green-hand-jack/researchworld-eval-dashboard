"""Table D: sensitivity of the floor, the excess over it and k* to the factor rank and (Open LLM) to the grouping.

usage: python3 -m figtab.make_table_rank RESULTS_DIR OUT_DIR     (repo root as cwd)
Reads, for each row, ct_curves.csv and ct_kstar.csv (split G, subset fixed): MTEB RESULTS_DIR/sens_rank/rank{4,8,12}/ and the main run RESULTS_DIR/ (inner-CV rank);
(the Open LLM rows are Table E, make_table_olb_groups.py).
Fixed-rank rows use 20 of the 50 splits, the main runs 50. k* is read at delta_floor and at 0.25 of the floor RMSE (`frac_0.25`), measured [90% group-bootstrap
interval] and predicted by T1 (grid values; 9999 = not reached on the grid).
"""
import sys, pathlib
import pandas as pd
from figtab import provenance

res = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
BLOCKS = [("MTEB", [5, 20, 80], [("4", "sens_rank/rank4"), ("8", "sens_rank/rank8"), ("12", "sens_rank/rank12"), ("inner CV", ".")])]


def kk(x): return "$>$max" if x >= 9999 else f"{int(round(x))}"


def kci(r):
    return kk(r.k_emp) if r.k_emp_lo == r.k_emp_hi else f"{kk(r.k_emp)} [{kk(r.k_emp_lo)}, {kk(r.k_emp_hi)}]"


L = ["\\begingroup\\scriptsize\\centering\\setlength{\\tabcolsep}{4pt}\n", "\\begin{tabular}{@{}l r rrr rr rr@{}}\\toprule\n",
     " & & \\multicolumn{3}{c}{excess over the floor (points)} & \\multicolumn{2}{c}{$k^*$ at $\\delta_{\\text{floor}}$} & \\multicolumn{2}{c}{$k^*$ at 0.25 floor} \\\\\\cmidrule(lr){3-5}\\cmidrule(lr){6-7}\\cmidrule(l){8-9}\n",
     "factor rank & floor & $k=5$ & $k=20$ & $k=80$ & measured & T1 & measured & T1 \\\\\\midrule\n"]
used = []; rows_meta = {}
for title, KS, rows in BLOCKS:
    for lab, d in rows:
        base = res / d
        cur = pd.read_csv(base / "ct_curves.csv"); ks = pd.read_csv(base / "ct_kstar.csv"); used += [base / "ct_curves.csv", base / "ct_kstar.csv"]
        c = cur[(cur.split == "G") & (cur["subset"] == "fixed") & (cur.method == "S6+P5")].set_index("k")
        kz = ks[(ks.split == "G") & (ks["subset"] == "fixed")].set_index("epsilon_name")
        ns = float(c.n_splits_mean.iloc[0])
        ex = " & ".join(f"{c.loc[k, 'excess_raw']:.2f}" for k in KS)
        star = '$^\\ast$' if ns < 40 else ''
        a, b = kz.loc["delta_floor"], kz.loc["frac_0.25"]
        L.append(f"{lab}{star} & {c.floor_raw.iloc[0]:.2f} & {ex} & {kci(a)} & {kk(a.k_pred)} & {kci(b)} & {kk(b.k_pred)} \\\\\n")
        rows_meta[f"{title}|{lab}"] = dict(n_splits=ns, n_models=int(c.n_models_at_k.iloc[0]), n_groups=int(c.n_groups.iloc[0]))
L.append("\\bottomrule\\end{tabular}\n\\endgroup\n")
(out / "tabD_rank_sensitivity.tex").write_text("".join(L))
provenance.write(out / "tabD_rank_sensitivity.tex", used, {"data scope": "split G, fixed k_max subset, S6+P5, common target set; $^*$ = 20 of the 50 splits (fixed-rank rows); other rows 50 splits",
                                                          "rows": rows_meta, "script": "figtab/make_table_rank.py"}, root=res)
