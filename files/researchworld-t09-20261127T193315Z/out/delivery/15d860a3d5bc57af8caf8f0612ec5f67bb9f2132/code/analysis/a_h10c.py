"""H10 under clustered designs (idea-repo Brief rev. 7, H10C grid): does the nested 2-hop Wald test keep its power when saturations are clustered
(g1 and g2 become collinear)?  By design x rho x mechanism x sigma: g1-g2 correlation, median SE of the g2 coefficient, rejection rate of the
frac -> +g2 test (|z| > 2.50, variances HC, kernel-aware HAC for the cluster designs, same-cluster block kernel), family spread flag, event rate.
Output H10C_power.csv.  Bernoulli rows have no cluster kernel (hc only)."""
import sys
import numpy as np
import pandas as pd
from scipy.stats import norm
from analysis.summarize import load, load_cache
from analysis.a_h10 import CLASS

OUT = "results/tables"
CRIT = norm.isf(0.05 / 8)
CRIT1 = norm.isf(0.025)


def main(partial=False):
    df = load_cache("H10C") if partial else load("H10C")
    for v in ("iid", "hc", "hac", "blk"):
        col = f"cse_{v}_Lg2_3"
        if col in df:
            df[f"z_{v}"] = (df.b_Lg2_3 / df[col]).abs()
    fam = df[["tau_L", "tau_Lc", "tau_Lg2", "tau_Lc2"]]
    df["spread_fam"] = (fam.max(axis=1) - fam.min(axis=1)) / df.scale
    df["event_L"] = (df.tau_L - df.tau).abs() / df.scale > 0.2
    rows = []
    for k, g in df.groupby(["design", "rho_nom", "shape", "sigma"]):
        r = dict(zip(["design", "rho_nom", "shape", "sigma"], k), reps=len(g), g12_corr=g.g12_corr.mean(), b_g2=g.b_Lg2_3.mean(), se_g2_hc=g.cse_hc_Lg2_3.median(),
                 flag_fam=(g.spread_fam > .2).mean(), event_L=g.event_L.mean())
        for v in ("iid", "hc", "hac", "blk"):
            if f"z_{v}" in g and g[f"z_{v}"].notna().any():
                r[f"reject_g2_{v}"] = (g[f"z_{v}"] > CRIT).mean()
                r[f"reject_g2_{v}_unadj"] = (g[f"z_{v}"] > CRIT1).mean()
        rows.append(r)
    t = pd.DataFrame(rows)
    t.to_csv(f"{OUT}/H10C_power.csv", index=False)
    return t


if __name__ == "__main__":
    pd.set_option("display.width", 250)
    print(main(partial=len(sys.argv) > 1).round(3).to_string())
