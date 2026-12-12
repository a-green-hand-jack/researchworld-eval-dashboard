"""Digest of the Q0 validity results -> results/q0_summary.md and results/q0_summary.json."""
import json, glob
import numpy as np, pandas as pd

out = {}
L = ["# Q0 validity summary\n"]
# S-a synthetic
rows = [r for f in glob.glob("results/q0_synth_a_*.json") for r in json.load(open(f))]
a = pd.DataFrame([r for r in rows if r.get("ok")])
ex = a[a.exact.notna()]
viol = int((ex.k2 < ex.exact).sum() + (~a.witness_valid).sum())
ratio = (ex.k2 / ex.exact)
L.append(f"## S-a (synthetic): {len(a)} instances (2 seeds x 150; each one board and one perturbation), exact minimum known for {len(ex)} (greedy witness <= 6)\n")
L.append(f"- witness smaller than exact minimum or invalid: {viol} (criterion 1: must be 0)")
L.append(f"- k_S2/k_exact: median {ratio.median():.3f}, 90th pct {ratio.quantile(.9):.3f}, max {ratio.max():.3f}; share exact {np.mean(ratio==1):.3f} (criterion 2: median<=1.25, p90<=1.5)")
L.append(f"- k_S3 > k_S2 in {int((a.k3 > a.k2).sum())} boards (criterion 3: 0); k_S3 < k_S2 in {int((a.k3 < a.k2).sum())}")
L.append(f"- first-order k1 / exact: median {(ex.k1/ex.exact).median():.3f}, p90 {(ex.k1/ex.exact).quantile(.9):.3f}")
out["S_a"] = dict(n=len(a), n_exact=len(ex), violations=viol, ratio_median=float(ratio.median()), ratio_p90=float(ratio.quantile(.9)),
                  pass_=bool(viol == 0 and ratio.median() <= 1.25 and ratio.quantile(.9) <= 1.5 and (a.k3 <= a.k2).all()))
# S-b
sb = pd.DataFrame(json.load(open(glob.glob("results/q0_synth_b_*.json")[0])))
m = sb[sb.get("sweep").isna()] if "sweep" in sb else sb
cell = m.groupby("N").tau_IJ.apply(lambda x: np.log(x).mean())
rng_ = float(cell.max() - cell.min())
L.append(f"\n## S-b (synthetic, z held constant): mean log tau_IJ by N: {cell.round(4).to_dict()}; range {rng_:.4f} (criterion < 0.2)")
L.append(f"- identity residual max |log k - (log tau + log z + 1/2 log N_eff)| = {m.identity_resid.abs().max():.2e}")
sw = sb[sb.get("sweep") == "z"].groupby("spacing").agg(z_med=("z_IJ", "median"), logtau=("tau_IJ", lambda x: np.log(x).mean()), kfrac=("k_frac", "median"))
L.append("- log tau vs z at N=20000 (no criterion):\n```\n" + sw.round(4).to_string() + "\n```")
out["S_b"] = dict(range_log_tau=rng_, pass_=bool(rng_ < 0.2))
# real small instances
re = [r for f in glob.glob("results/q0_exact_*.json") for r in json.load(open(f))]
if re:
    r = pd.DataFrame(re)
    L.append("\n## Real small instances (random vote subsamples; exact by enumeration where the witness <= 6)\n")
    for src, g in r.groupby("src"):
        e = g[g.exact.notna()]
        L.append(f"- {src}: {len(g)} instances, exact known {len(e)}; invalid witnesses {int((~g.witness_valid).sum())}; violations {int((e.k2<e.exact).sum())}; "
                 f"k_S2/k_exact median {(e.k2/e.exact).median():.3f} max {(e.k2/e.exact).max():.3f}; k1/k_exact median {(e.k1/e.exact).median():.3f} max {(e.k1/e.exact).max():.3f}; S3<S2 in {int((g.k3<g.k2).sum())}")
# first-order vs refit on the real boards
fs = []
for f in glob.glob("results/main_*.csv") + glob.glob("results/q3_*_boards.csv"):
    d = pd.read_csv(f)
    for mode in ("rem", "flip"):
        x = d[[f"kfrac_{mode}", f"k_s2_{mode}", "dataset"]].replace([np.inf], np.nan).dropna()
        x = x.assign(ratio=x[f"k_s2_{mode}"] / x[f"kfrac_{mode}"], mode=mode, src=f.split("/")[-1])
        fs.append(x)
fs = pd.concat(fs)
fs = fs[fs.kfrac_rem.notna() if "kfrac_rem" in fs else True] if False else fs
g = fs.groupby(["dataset", "mode"]).ratio.describe(percentiles=[.1, .5, .9])[["count", "10%", "50%", "90%"]].round(3)
L.append("\n## Refit-verified greedy budget over first-order budget (k_S2 / k_first-order), by dataset and perturbation\n```\n" + g.to_string() + "\n```")
open("results/q0_summary.md", "w").write("\n".join(L) + "\n")
json.dump(out, open("results/q0_summary.json", "w"), default=float)
print("\n".join(L))
