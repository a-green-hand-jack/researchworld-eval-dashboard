"""Table 2 (claim C2): named sign changes of the REG-L bias in the treatment probability p (ER n = 4000, d = 16, sigma = 1, p grid .10..90 step .05).
Inputs: results/tables/pstar_pred.csv (zeros of the exact projection bias, written before the cells ran; one value per graph draw) and pstar.csv
(measured zeros: linear interpolation of the measured bias between grid points; interval = 2.5 / 97.5 percentiles of 2000 parametric-bootstrap draws on the Monte Carlo s.e. of the bias).
Predicted p* below is the mean over the three graph draws (`roots_predicted` of pstar.csv).  One row per sign change."""
import pathlib
import pandas as pd
from figlib import table

OUT = pathlib.Path(__file__).resolve().parent.parent / "tables"
OUT.mkdir(exist_ok=True)
P = table("pstar").set_index("rname")
NAMES = [("pow0.5", r"$g^{1/2}$"), ("pow3.0", r"$g^{3}$"), ("exp-3.0", r"$e^{-3g}$"), ("thresh0.0", "logistic threshold")]
rows = []
for k, lab in NAMES:
    r = P.loc[k]
    pm, lo, hi, pp = (str(r[c]).split(";") for c in ("roots_measured", "roots_boot_lo", "roots_boot_hi", "roots_predicted"))
    assert len(pm) == len(lo) == len(hi) == len(pp) == int(r.n_roots_measured) == int(r.n_roots_predicted) and r.boot_share_same_count == 1.0
    for i in range(len(pm)):
        rows.append((lab if i == 0 else "", "%s" % pp[i].lstrip("0") if pp[i].startswith("0") else pp[i],
                     "%s\;[%s, %s]" % (pm[i].lstrip("0"), lo[i].lstrip("0"), hi[i].lstrip("0")), "%d / %d" % (int(r.n_roots_measured), int(r.n_roots_predicted))))
# predicted values are written to 3 decimals as in pstar.csv ('0.288' -> '.288')
body = " \\\\\n".join("%s & %s & $%s$ & %s" % row for row in rows)
tex = ("{\\footnotesize\n\\setlength{\\tabcolsep}{5pt}\n\\begin{tabular}{@{}lccc@{}}\n\\toprule\n"
       "response $h(g)$ & predicted $p^\\ast$ & measured $p^\\ast$ [95\\% interval] & sign changes (meas. / pred.) \\\\\n\\midrule\n" + body + " \\\\\n\\bottomrule\n\\end{tabular}}\n")
(OUT / "tab2_pstar.tex").write_text(tex)
print(tex)
