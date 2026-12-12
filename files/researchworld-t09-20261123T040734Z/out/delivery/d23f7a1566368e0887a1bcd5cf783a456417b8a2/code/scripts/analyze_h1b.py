"""H1b / H1c (PREREG A1.7) on grids e15 (fixed ER n=5000, assignment only, no unit heterogeneity) and e16 (fixed d^2/n).
python3 scripts/analyze_h1b.py [e15 e16] -> results/summary/h1b_<grid>.csv: per cell x estimator, mean SE / design sd for each standard error
(se_mean_<x> / sd, mean SE over replicates), with the mechanism, the idiosyncratic-noise level and the misfit share."""
import sys

import pandas as pd

sys.path.insert(0, "scripts")
from export_tidy import mechanism  # noqa: E402

SE = ["iid", "hc2", "hc3", "sand2", "sand2hc", "crve", "rerand", "rerandG"]
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
for g in sys.argv[1:] or ["e15"]:
    d = pd.read_csv(f"results/summary/{g}.csv")
    d = d[d.est.isin(["REG-L", "REG-L2", "REG-Q"])].copy()
    if "tag" not in d:
        d["tag"] = float("nan")
    d["mechanism"] = d.apply(mechanism, axis=1)
    if "out.sigma_alpha" not in d:
        d["out.sigma_alpha"] = float("nan")
    d["noise"] = d["out.sigma"].fillna(0) ** 2 + d["out.sigma_alpha"].fillna(0) ** 2
    d["noise"] = d["noise"] ** 0.5
    d["bias_over_sd"] = d.bias / d.sd
    for s in SE:
        if f"se_mean_{s}" in d:
            d[f"ratio_{s}"] = d[f"se_mean_{s}"] / d.sd
    keep = ["graph.kind", "graph.n", "graph.d", "mechanism", "out.shape", "out.sigma", "out.sigma_alpha", "est", "n", "d2_over_n", "ball2", "n_indep",
            "sd", "bias", "bias_over_sd"] + [f"ratio_{s}" for s in SE if f"ratio_{s}" in d]
    d["d2_over_n"] = d["graph.d"] ** 2 / d["graph.n"]
    d = d[[c for c in keep if c in d]]
    d.to_csv(f"results/summary/h1b_{g}.csv", index=False)
    print(g); print(d.round(3).to_string())
