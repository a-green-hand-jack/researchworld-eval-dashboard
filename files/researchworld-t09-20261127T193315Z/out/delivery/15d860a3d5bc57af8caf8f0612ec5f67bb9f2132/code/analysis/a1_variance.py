"""E1: P1 (iid variance), P2 (design variance, HAC), P3 (exact projection bias) -- per cell tables."""
import sys
import numpy as np
import pandas as pd
from analysis.summarize import load, load_cache, graph_bootstrap

OUT = "results/tables"


def cellfn(est):
    def fn(s):
        e = s[f"tau_{est}"] - s["tau"]
        b = e.mean()
        # within-graph (assignment-only) sd
        wsd = np.sqrt(e.groupby(s["g"]).var(ddof=0).mean())
        d = dict(bias=b, sd=e.std(ddof=0), sd_assign=wsd, rmse=np.sqrt((e ** 2).mean()),
                 scale=s["scale"].mean(), proj_bias=(s[f"proj_{est}"] - s["tau"]).mean(),
                 Lpop=s[f"Lpop_{est}"].mean())
        for k in ("iid", "hc", "hac"):
            c = f"se_{k}_{est}"
            if c in s:
                d["se_" + k] = np.sqrt((s[c] ** 2).mean())
                d["cov_" + k] = float((e.abs() <= 1.96 * s[c]).mean())
        return d
    return fn


def main(partial=False):
    df = load_cache("E1") if partial else load("E1")
    out = []
    for est in ("L", "O", "G"):
        if f"tau_{est}" not in df:
            continue
        r = graph_bootstrap(df, cellfn(est), ["tag", "mech_name", "n_", "d_", "p_"], B=200)
        r["est"] = est
        out.append(r)
    out = pd.concat(out)
    import os
    os.makedirs(OUT, exist_ok=True)
    out.to_csv(f"{OUT}/E1_cells.csv", index=False)
    return out


if __name__ == "__main__":
    o = main(partial=len(sys.argv) > 1)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(o[(o.est == "L")][["tag", "mech_name", "n_", "d_", "p_", "bias", "proj_bias", "sd", "sd_assign", "se_iid", "se_hc", "se_hac", "cov_hac", "Lpop"]].round(4).to_string())
