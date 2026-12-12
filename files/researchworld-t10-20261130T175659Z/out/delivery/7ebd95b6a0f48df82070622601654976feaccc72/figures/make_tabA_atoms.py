"""Appendix table: the four quantile rows excluded from Table 1 block B / Fig. 4 because the pool quantile sits at an atom of Y
(story-repo#8). From quantile_atoms.csv (atom mass and gap), coverage_secondary.csv (E8 coverage of each method over its cells)
and headroom_screen_secondary.csv (the E1b ratio, shown only to say it is void). Writes tabA_atoms.tex (a tabular only).
Usage: python3 make_tabA_atoms.py [results_dir] [out.tex]"""
import os, sys
import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
rd = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "code", "results")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "tabA_atoms.tex")
NAME = {"gene_expression": "gene expression", "census_income": "census income", "census_education": "census education"}

a = pd.read_csv(os.path.join(rd, "quantile_atoms.csv")); a = a[a.atom_flag.astype(bool)]
c = pd.read_csv(os.path.join(rd, "coverage_secondary.csv"))
h = pd.read_csv(os.path.join(rd, "headroom_screen_secondary.csv"))

def span(x): return f"{100 * x.min():.0f}--{100 * x.max():.0f}"
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{4pt}", r"\begin{tabular}{@{}llrrcccc@{}}", r"\toprule",
     r" & & & & & \multicolumn{2}{c}{E8 coverage range (\%)} & \\", r"\cmidrule(lr){6-7}",
     r"Data & $\tau$ & $q_\tau$ & mass at $q_\tau$ & gap & Lab. & PPI++ & E1b ratio$^\dagger$ \\", r"\midrule"]
nruns = set()
for _, r in a.iterrows():
    cc = c[(c.dataset == r.dataset) & (c.estimand == f"quantile_{r.tau:g}") & c.atom_flag.astype(bool)]
    if len(cc):
        lab, pp = span(cc[cc.method == "classical"].coverage), span(cc[cc.method == "ppipp"].coverage)
        nruns.add(int(cc.groupby(["method", "n", "N_over_n"]).ngroups))
        assert (cc.n_draws == cc.n_draws.iloc[0]).all()
    else:
        lab = pp = "not run"
    e = h[(h.dataset == r.dataset) & (h.estimand == f"quantile_{r.tau:g}") & (h.N_over_n == 10) & (h.n == 100) & (h.step == "1d_calibration_f")]
    ratio = f"({e.width_ratio_ceiling.iloc[0]:.2f})" if len(e) else "--"
    L.append(f"{NAME[r.dataset]} & {r.tau:g} & {r.q:g} & {r.mass_at_q:.3f} & {r.atom_gap:.3f} & {lab} & {pp} & {ratio} \\\\".replace("& 0.", "& .").replace("& (0.", "& (."))
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(out, "w").write("\n".join(L) + "\n")
print("wrote", out, "cells per method:", nruns, "draws:", sorted(c.n_draws.unique()))
