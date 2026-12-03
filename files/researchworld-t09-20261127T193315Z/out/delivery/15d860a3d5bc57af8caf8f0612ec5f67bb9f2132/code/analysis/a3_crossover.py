"""E3: regression vs HT/Hajek (relaxed exposure) over d, curvature, noise, p  (P4)."""
import os
import sys
import numpy as np
import pandas as pd
from analysis.summarize import load, load_cache, graph_bootstrap

OUT = "results/tables"
GRID = os.environ.get("GRID", "E3")
KRS = [0.0, 0.1, 0.2, 0.3, 0.4]


CI_COLS = ["rmse_L", "rmse_O", "rmse_designbased_best", "rmse_HAJ_rule"]


def cell_row(s, d=None, p=None, kap=None, sg=None):
    """one cell's summary (also called on graph-bootstrap resamples)"""
    sc = s["scale"].mean()
    row = dict(d=d, p=p, kappa=kap, sigma=sg, scale=sc, n_rep=len(s), n_graphs=s.g.nunique())
    for e in ("DM", "L", "Q", "O"):
        err = s[f"tau_{e}"] - s["tau"]
        row[f"rmse_{e}"], row[f"bias_{e}"], row[f"sd_{e}"] = np.sqrt((err ** 2).mean()), err.mean(), err.std()
    for kr in KRS:
        err = s[f"tau_HT_{kr}"] - s["tau"]
        row[f"rmse_HT{kr}"], row[f"bias_HT{kr}"] = np.sqrt((err ** 2).mean()), err.mean()
        h = (s[f"tau_HAJ_{kr}"] - s["tau"]).dropna()
        row[f"def_HAJ{kr}"] = len(h) / len(s)
        row[f"rmse_HAJ{kr}"] = np.sqrt((h ** 2).mean()) if len(h) > 5 else np.nan
        row[f"bias_HAJ{kr}"] = h.mean() if len(h) > 5 else np.nan
        row[f"nexp{kr}"] = s[f"nexp_{kr}"].mean()
    # oracle-best relaxation (HT; Hajek restricted to >=90% defined) and declared design-only rule
    ht = {kr: row[f"rmse_HT{kr}"] for kr in KRS}
    hj = {kr: row[f"rmse_HAJ{kr}"] for kr in KRS if row[f"def_HAJ{kr}"] >= 0.9 and not np.isnan(row[f"rmse_HAJ{kr}"])}
    row["rmse_HT_best"], row["kr_HT_best"] = min((v, k) for k, v in ht.items())
    row["rmse_HAJ_best"], row["kr_HAJ_best"] = min((v, k) for k, v in hj.items()) if hj else (np.nan, np.nan)
    ok = [kr for kr in KRS if row[f"nexp{kr}"] >= 30]
    kr_rule = min(ok) if ok else max(KRS)
    row["kr_rule"] = kr_rule
    row["rmse_HT_rule"] = row[f"rmse_HT{kr_rule}"]
    row["rmse_HAJ_rule"] = row[f"rmse_HAJ{kr_rule}"] if row[f"def_HAJ{kr_rule}"] >= 0.9 else np.nan
    best_ht = np.nanmin([row["rmse_HT_best"], row["rmse_HAJ_best"]])
    row["rmse_designbased_best"] = best_ht
    row["reg_beats_design"] = row["rmse_L"] < best_ht
    row["reg_beats_DM"] = row["rmse_L"] < row["rmse_DM"]
    return row


def main(partial=False):
    df = load_cache(GRID) if partial else load(GRID)
    rows = [cell_row(s, d, p, kap, sg) for (d, p, kap, sg), s in df.groupby(["d_", "p_", "kappa", "sigma"])]
    out = pd.DataFrame(rows).sort_values(["p", "kappa", "sigma", "d"])
    # 95% CIs (resampling realised graphs, as in the other tables) for the columns plotted in F4
    ci = graph_bootstrap(df, lambda s: {k: cell_row(s)[k] for k in CI_COLS}, ["d_", "p_", "kappa", "sigma"], B=200)
    ci = ci.rename(columns={"d_": "d", "p_": "p"})[["d", "p", "kappa", "sigma"] + [c for k in CI_COLS for c in (k + "_lo", k + "_hi")]]
    out = out.merge(ci, on=["d", "p", "kappa", "sigma"], how="left")
    os.makedirs(OUT, exist_ok=True)
    out.to_csv(f"{OUT}/{GRID}_cells.csv", index=False)
    return out


if __name__ == "__main__":
    o = main(partial=len(sys.argv) > 1)
    pd.set_option("display.width", 250)
    print(o[["d", "p", "kappa", "sigma", "n_graphs", "rmse_DM", "rmse_L", "rmse_Q", "rmse_O", "rmse_HT_best", "kr_HT_best", "rmse_HAJ_best", "kr_HAJ_best", "rmse_HT_rule", "kr_rule", "reg_beats_design"]].round(3).to_string())
