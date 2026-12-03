"""E3c: exposure-based (HT / Hajek at relaxations kr) vs regression as n grows (H8 along n).

Per (d, kappa, n): RMSE with graph-bootstrap 95% CIs for DM, REG-L/Q/O and HT/Hajek at each relaxation;
the oracle-best design-based estimator (smallest RMSE over HT/Hajek x kr, Hajek only where defined in >= 90%
of replicates) and the declared design-only rule (smallest kr with mean #exposed >= 30)."""
import numpy as np
import pandas as pd
from analysis.summarize import load, err_summary

OUT = "results/tables"
KRS = [0.0, 0.1, 0.2, 0.3]


def main():
    df = load("E3c")
    group = ["d_", "kappa", "n_"]
    ests = ["DM", "L", "Q", "O"] + [f"HT_{k}" for k in KRS] + [f"HAJ_{k}" for k in KRS]
    parts = [err_summary(df, e, group, B=300) for e in ests]
    t = pd.concat(parts, ignore_index=True)
    nexp = df.groupby(group)[[f"nexp_{k}" for k in KRS]].mean().reset_index()
    t.to_csv(f"{OUT}/E3c_errors.csv", index=False)
    nexp.to_csv(f"{OUT}/E3c_nexp.csv", index=False)
    rows = []
    for key, s in t.groupby(group):
        r = dict(zip(group, key))
        for e in ("DM", "L", "Q", "O"):
            x = s[s.est == e].iloc[0]
            r[f"rmse_{e}"], r[f"lo_{e}"], r[f"hi_{e}"], r[f"bias_{e}"] = x.rmse, x.rmse_lo, x.rmse_hi, x.bias
        dsg = s[s.est.str.startswith(("HT_", "HAJ_")) & (s.frac_defined >= 0.9)]
        b = dsg.loc[dsg.rmse.idxmin()]
        r.update(rmse_design_best=b.rmse, lo_design_best=b.rmse_lo, hi_design_best=b.rmse_hi, design_best=b.est,
                 bias_design_best=b.bias)
        ne = nexp[(nexp.d_ == key[0]) & (nexp.kappa == key[1]) & (nexp.n_ == key[2])].iloc[0]
        ok = [k for k in KRS if ne[f"nexp_{k}"] >= 30]
        kr = min(ok) if ok else max(KRS)
        rule = s[s.est == f"HT_{kr}"].iloc[0]
        r.update(kr_rule=kr, rmse_HT_rule=rule.rmse, nexp_rule=ne[f"nexp_{kr}"])
        r["design_beats_L"] = r["rmse_design_best"] < r["rmse_L"]
        r["design_beats_O"] = r["rmse_design_best"] < r["rmse_O"]
        r["design_clearly_beats_L"] = r["hi_design_best"] < r["lo_L"]
        rows.append(r)
    out = pd.DataFrame(rows)
    out.to_csv(f"{OUT}/E3c_cells.csv", index=False)
    return out


if __name__ == "__main__":
    o = main()
    pd.set_option("display.width", 250)
    print(o[["d_", "kappa", "n_", "rmse_DM", "rmse_L", "rmse_O", "rmse_design_best", "design_best", "rmse_HT_rule", "nexp_rule",
             "design_beats_L", "design_clearly_beats_L"]].round(3).to_string())
