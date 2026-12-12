"""Table 1 (claim C5) and its full appendix grid: normalised RMSE (RMSE / S, S = 2) under 15 response mechanisms.
Inputs: results/tables/stress_summary.csv (block `mech`: pooled over 4 graphs x 2 noise levels = 8 cells; `nrmse`, `nrmse_min`, `nrmse_max`)
and results/tables/cells_stress.csv (per cell: `nrmse`, `bias`, `sd`, `rmse_gsd`, `ng`).
  * main table (tables/tab1_mechanisms.tex): 11 mechanisms (the convex variants of the four paired mechanisms are in the appendix grid),
    pooled nrmse, bold = smallest in the row, dagger = bias-dominated (|bias| > sd in more than half of the 8 cells).
  * appendix grid (tables/tab_a_stress_full.tex): all 15 mechanisms, nrmse with the worst-to-best range over the graph x noise cells,
    and the half-width of the 95% interval over graph draws (1.96 SE; SE_cell = rmse_gsd / sqrt(ng) / S, pooled over the 8 cells).
Intervals: cells_stress has no replicate-level CI for the pooled number, so the table reports graph-draw SE (small) and the cell range (large);
the per-cell paired CIs are in h3_stress.csv (ratios to REG-L)."""
import numpy as np
import pandas as pd
from figlib import RESULTS, S_NORM, table
import pathlib

OUT = pathlib.Path(__file__).resolve().parent.parent / "tables"
OUT.mkdir(exist_ok=True)
EST = [("DM", "DM"), ("HJ25", r"H\'ajek$_{.25}$"), ("L", "REG-L"), ("Q", "REG-Q"), ("G", "REG-G"), ("O", "REG-O")]
NAMES = {
    "tau0_lin": "zero net effect, linear", "tau0_conc": "zero net effect, concave", "tau0_conv": "zero net effect, convex",
    "compete_conc": "opposing spillover, concave", "compete_conv": "opposing spillover, convex",
    "hdir_conc": "heterogeneous direct, concave", "hdir_conv": "heterogeneous direct, convex",
    "hdeg_conc": "degree-dependent spill, concave", "hdeg_conv": "degree-dependent spill, convex",
    "cnt": "count exposure", "cntsat": "saturating count exposure", "thresh": "threshold exposure",
    "inter": "treated-only spillover", "peer": r"peer equilibrium $\rho{=}0.5$", "peer8": r"peer equilibrium $\rho{=}0.8$",
}
MAIN = ["tau0_lin", "tau0_conc", "compete_conc", "hdir_conc", "hdeg_conc", "cnt", "cntsat", "thresh", "inter", "peer", "peer8"]
ORDER = ["tau0_lin", "tau0_conc", "tau0_conv", "compete_conc", "compete_conv", "hdir_conc", "hdir_conv", "hdeg_conc", "hdeg_conv",
         "cnt", "cntsat", "thresh", "inter", "peer", "peer8"]

s = table("stress_summary"); s = s[s.block == "mech"].set_index(["scen", "est"])
c = table("cells_stress"); c = c[c.cell.str.startswith("stress.mech.")].copy()
c["scen"] = c.cell.str.split(".").str[3]
c["se"] = c.rmse_gsd / np.sqrt(c.ng) / S_NORM
c["bdom"] = c.bias.abs() > c.sd
g = c.groupby(["scen", "est"]).agg(nr=("nrmse", "mean"), se=("se", lambda x: np.sqrt((x ** 2).sum()) / len(x)),
                                   bdom=("bdom", "sum"), n=("bdom", "size"))
assert np.allclose(g.nr, s.loc[g.index].nrmse, atol=1e-4)
HALF = 1.96 * g.se
print("max 95%% half-width over graph draws: %.3f; cells per row: %s" % (HALF.max(), sorted(g.n.unique())))


def fmt(v):
    return "%.2f" % v


def main():
    rows = []
    for sc in MAIN:
        v = {e: g.loc[(sc, e)].nr for e, _ in EST}
        best = min(v.values())
        cells = []
        for e, _ in EST:
            t = fmt(v[e])
            if round(v[e], 2) <= round(best, 2) + 1e-9:
                t = r"\textbf{%s}" % t
            if g.loc[(sc, e)].bdom > g.loc[(sc, e)].n / 2:
                t += r"$^\dagger$"
            cells.append(t)
        rows.append("%s & %s \\\\" % (NAMES[sc], " & ".join(cells)))
    head = "mechanism & " + " & ".join(h for _, h in EST) + " \\\\"
    tex = ("{\\footnotesize\n\\setlength{\\tabcolsep}{4pt}\n\\begin{tabular}{@{}lcccccc@{}}\n\\toprule\n" + head + "\n\\midrule\n" +
           "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}}\n")
    (OUT / "tab1_mechanisms.tex").write_text(tex)


def full():
    parts = []
    for grp in (EST[:3], EST[3:]):
        rows = []
        for sc in ORDER:
            cells = []
            for e, _ in grp:
                r = s.loc[(sc, e)]; h = HALF.loc[(sc, e)]
                t = "%.2f$\\pm$%s [%.2f,%.2f]" % (r.nrmse, ("%.3f" % h)[1:], r.nrmse_min, r.nrmse_max)
                if g.loc[(sc, e)].bdom > g.loc[(sc, e)].n / 2:
                    t += r"$^\dagger$"
                cells.append(t)
            rows.append("%s & %s \\\\" % (NAMES[sc], " & ".join(cells)))
        head = "mechanism & " + " & ".join(h for _, h in grp) + " \\\\"
        parts.append("\\begin{tabular}{@{}lccc@{}}\n\\toprule\n" + head + "\n\\midrule\n" + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}")
    tex = "{\\footnotesize\n\\setlength{\\tabcolsep}{4pt}\n" + "\n\n\\medskip\n".join(parts) + "}\n"
    (OUT / "tab_a_stress_full.tex").write_text(tex)


main(); full()
print("wrote", OUT / "tab1_mechanisms.tex", OUT / "tab_a_stress_full.tex")
