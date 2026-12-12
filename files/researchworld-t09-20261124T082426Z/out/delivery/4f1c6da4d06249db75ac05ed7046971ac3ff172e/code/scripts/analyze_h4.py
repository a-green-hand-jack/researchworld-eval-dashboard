"""H4 (grid e11): observed-graph error fraction q x interference range. Needs results/summary/e11.csv (python scripts/summarize.py e11).
Writes results/summary/h4_table.csv: per graph x mechanism x estimator x q, the bias and RMSE (normalised by the outcome scale) with the
cell's bootstrap CI, and the ratio of the RMSE to its value at q = 0 and to DM's."""
import os

import pandas as pd

root = os.path.join(os.path.dirname(__file__), "..")
s = pd.read_csv(os.path.join(root, "results/summary/e11.csv"))
s["graph"] = s["graph.kind"]; s["mechanism"] = s["tag"]; s["q"] = s["obs_err"]
k = ["graph", "mechanism", "q"]
dm = s[s.est == "DM"].set_index(k).sort_index()
q0 = s[s.q == 0].set_index(["graph", "mechanism", "est"]).sort_index()
s = s[s.est != "DM"].copy()
s["rmse_vs_dm"] = [r.rmse / dm.loc[(r.graph, r.mechanism, r.q), "rmse"] for r in s.itertuples()]
s["rmse_vs_q0"] = [r.rmse / q0.loc[(r.graph, r.mechanism, r.est), "rmse"] for r in s.itertuples()]
s["beats_dm"] = [r.rmse_hi < dm.loc[(r.graph, r.mechanism, r.q), "rmse_lo"] for r in s.itertuples()]
cols = ["graph", "mechanism", "est", "q", "n", "bias_norm", "bias_norm_se", "rmse_norm", "rmse_norm_lo", "rmse_norm_hi", "rmse_vs_dm", "rmse_vs_q0", "beats_dm"]
t = s[cols].sort_values(["mechanism", "est", "graph", "q"])
t.to_csv(os.path.join(root, "results/summary/h4_table.csv"), index=False)
pd.set_option("display.width", 250); pd.set_option("display.max_rows", 500)
print(t.groupby(["mechanism", "est", "q"]).agg(med_bias=("bias_norm", "median"), med_rmse=("rmse_norm", "median"), max_rmse=("rmse_norm", "max"), med_vs_dm=("rmse_vs_dm", "median"),
                                              n_beats_dm=("beats_dm", "sum"), n=("beats_dm", "size")).round(3).to_string())
