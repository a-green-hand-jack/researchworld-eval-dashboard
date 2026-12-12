"""e14 (PREREG A1.7): fraction of the spillover recovered, (est - beta)/(tau - beta) = 1 + bias/(tau - beta), by estimator, gamma/beta, response, graph/design.
python3 scripts/analyze_gamma.py -> results/summary/gamma_recovered.csv  (bias CI from bias_se; DM kept as baseline; beta = 1)"""
import numpy as np
import pandas as pd

d = pd.read_csv("results/summary/e14.csv")
d["setting"] = d["graph.kind"] + np.where(d["design.kind"] == "gcr", "-gcr", "")
d["indirect"] = d["tau"] - 1.0
d["recovered"] = 1 + d.bias / d.indirect  # (est - beta)/(tau - beta); bias = est - tau; 0 = DM-like, 1 = exact, >1 overshoots
d["rec_lo"], d["rec_hi"] = 1 + (d.bias - 1.96 * d.bias_se) / d.indirect, 1 + (d.bias + 1.96 * d.bias_se) / d.indirect
d["rmse_over_indirect"] = d.rmse / d.indirect
out = d[["setting", "out.shape", "out.gamma", "est", "n", "tau", "indirect", "bias", "bias_se", "sd", "rmse", "recovered", "rec_lo", "rec_hi", "rmse_over_indirect"]]
out.to_csv("results/summary/gamma_recovered.csv", index=False)
pd.set_option("display.width", 250, "display.max_rows", 400)
p = out.pivot_table(index=["setting", "out.shape", "out.gamma"], columns="est", values="recovered")
print(p.round(2).to_string())
