"""Second-model arm (Qwen2.5-1.5B-Instruct, 24-config menu): optimism against the closed form / plug-in predictor and reporter
coverage, from the tables written by make_tables.py (tags real_q25main, real_q25null, real_q25k1).
  python second_model_report.py --results results   ->  results/second_model_summary.csv"""
import argparse, os, sys, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe import theory

ap = argparse.ArgumentParser(); ap.add_argument("--results", default="results"); a = ap.parse_args()
sc = pd.read_csv(f"{a.results}/scaling_check.csv"); cs = pd.read_csv(f"{a.results}/cells_summary.csv")
dec = pd.read_csv(f"{a.results}/rq2_decisions.csv")
cs = cs[(cs.opt == "random") & cs.tag.str.startswith("real_q25")]
keep = ["tag", "n", "K", "G_rest", "G_rest_se"] + [f"{R}_{m}" for R in ("R0", "R1", "R3b") for m in ("bias_shift", "cov_adj_shift", "width")]
s = sc[sc.tag.str.startswith("real_q25")].merge(cs[keep], on=["tag", "n", "K"])
s["G_iid"] = [theory.G_pred(r.n, r.K, r.tau ** 2, r.sigma_d ** 2) for r in s.itertuples()]
for c, p in (("z_closed", "G_pred"), ("z_plugin", "G_plugin")):
    s[c] = (s.G_rest - s[p]) / s.G_rest_se
d = dec[dec.tag.str.startswith("real_q25") & (dec.opt == "random")][["tag", "n", "K"] + [c for c in dec.columns if c.endswith("false_claim") or c.endswith("_claim")]]
s = s.merge(d, on=["tag", "n", "K"], how="left")
s.round(5).to_csv(f"{a.results}/second_model_summary.csv", index=False)
m = s[s.tag == "real_q25main"]
print(m[["n", "K", "G_rest", "G_pred", "G_plugin", "z_closed", "z_plugin"]].round(3).to_string())
print("tau (pp)", 100 * m.tau.iloc[0], " K_eff/K", (m.K_eff / m.K).round(2).unique(), " max|z| closed", m.z_closed.abs().max(), "plugin", m.z_plugin.abs().max())
