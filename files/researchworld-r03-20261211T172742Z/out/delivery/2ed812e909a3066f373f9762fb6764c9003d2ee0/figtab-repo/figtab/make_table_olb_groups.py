"""Table E: Open LLM matrix, grouping (family stems vs uploaders) and factor rank (fixed 4, 8, 12, 24 vs inner CV): the floor, the excess over it and k*.

usage: python3 -m figtab.make_table_olb_groups RESULTS_DIR OUT_DIR     (repo root as cwd)
Reads, per row, ct_curves.csv, ct_kstar.csv and ct_decomposition.csv (split G, fixed k_max subset, S6+P5, common target set):
RESULTS_DIR/sens_rank_olb/rank{4,8,12,24}/ (20 of the 50 splits), RESULTS_DIR/olb/ (family stems, inner-CV rank, 50 splits), RESULTS_DIR/olb_uploader/ (uploaders, 50 splits).
Floor MSE / predicted noise = (noise_pred + noise_misfit) / noise_pred of ct_decomposition.csv (the floor-misfit ratio; matches summary_vs_stem.csv).
k* at delta_floor: measured [90% group-bootstrap interval] and predicted by T1 (grid values).
"""
import sys, pathlib
import pandas as pd
from figtab import provenance

res = pathlib.Path(sys.argv[1]); out = pathlib.Path(sys.argv[2]); out.mkdir(exist_ok=True)
KS = [1, 3, 13]
ROWS = [("family stems, inner CV (main)", "olb"), ("uploaders, inner CV", "olb_uploader"), ("family stems, rank 4", "sens_rank_olb/rank4"),
        ("family stems, rank 8", "sens_rank_olb/rank8"), ("family stems, rank 12", "sens_rank_olb/rank12"), ("family stems, rank 24", "sens_rank_olb/rank24")]


def kk(x): return "$>$max" if x >= 9999 else f"{int(round(x))}"


def kci(r):
    return kk(r.k_emp) if r.k_emp_lo == r.k_emp_hi else f"{kk(r.k_emp)} [{kk(r.k_emp_lo)}, {kk(r.k_emp_hi)}]"


L = ["\\begingroup\\scriptsize\\centering\\setlength{\\tabcolsep}{4pt}\n", "\\begin{tabular}{@{}l r r rrr rr@{}}\\toprule\n",
     " & & & \\multicolumn{3}{c}{excess over the floor (points)} & \\multicolumn{2}{c}{$k^*$ at $\\delta_{\\text{floor}}$} \\\\\\cmidrule(lr){4-6}\\cmidrule(l){7-8}\n",
     "hold-out groups, factor rank & floor & floor MSE / noise & " + " & ".join(f"$k={k}$" for k in KS) + " & measured & T1 \\\\\\midrule\n"]
used = []; meta = {}
for lab, d in ROWS:
    base = res / d; fs = [base / f for f in ("ct_curves.csv", "ct_kstar.csv", "ct_decomposition.csv")]; used += fs
    cur, ks, dec = (pd.read_csv(f) for f in fs)
    c = cur[(cur.split == "G") & (cur["subset"] == "fixed") & (cur.method == "S6+P5")].set_index("k")
    kz = ks[(ks.split == "G") & (ks["subset"] == "fixed") & (ks.epsilon_name == "delta_floor")].iloc[0]
    q = dec[(dec.split == "G") & (dec["subset"] == "fixed")].iloc[0]
    ratio = (q.noise_pred + q.noise_misfit) / q.noise_pred
    ns = float(c.n_splits_mean.iloc[0]); star = "$^\\ast$" if ns < 40 else ""
    ex = " & ".join(f"{c.loc[k, 'excess_raw']:.2f}" for k in KS)
    L.append(f"{lab}{star} & {c.floor_raw.iloc[0]:.2f} & {ratio:.2f} & {ex} & {kci(kz)} & {kk(kz.k_pred)} \\\\\n")
    meta[lab] = dict(n_splits=ns, n_models=int(c.n_models_at_k.iloc[0]), n_groups=int(c.n_groups.iloc[0]))
L.append("\\bottomrule\\end{tabular}\n\\endgroup\n")
(out / "tabE_olb_groups_rank.tex").write_text("".join(L))
provenance.write(out / "tabE_olb_groups_rank.tex", used, {"data scope": "Open LLM matrix, split G, fixed k_max subset, S6+P5, common target set; $^*$ = 20 of the 50 splits (fixed-rank rows); other rows 50 splits",
                                                          "rows": meta, "script": "figtab/make_table_olb_groups.py"}, root=res)
