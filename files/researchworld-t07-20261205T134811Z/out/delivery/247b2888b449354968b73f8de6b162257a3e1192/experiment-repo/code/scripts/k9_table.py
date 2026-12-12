"""K9 (route decomposition), Brief rev 10: contrasts at a fixed design or a fixed estimator, reported in full and fixed before they were read, from the per-case file
(no new run): design effect (strat/mean, latent/mean vs random/mean), predictor effect at a fixed design (random, strat, latent: pirt vs mean), the interaction of the
strat and random predictor effects, and ours vs the published baseline (latent/pirt vs anchor/pirt, as frozen); plus, labelled descriptive because they change design and
estimator together, latent/pirt vs strat/mean, anchor/pirt vs strat/mean and the 2x2 corner strat/pirt vs random/mean. Each is the paired log ratio of MAE on the same targets
(negative = first method better); the interaction is the difference of two such log ratios. x 4 regimes x 3 primary budgets; the pooled cell and every benchmark's own cell, on the
9 confirmation benchmarks and, labelled development / not independent, on the 4 development benchmarks. Nothing is selected.
python code/scripts/k9_table.py [--in results/per_case_primary.parquet] [--out results/k9_full.csv] [--summary results/k9_direction.csv]"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems import pool as P
from fewitems.data import DEV, CONFIRM, OPENLLM, HELM

ROLE = {**{b: "dev" for b in DEV}, **{b: "confirm" for b in CONFIRM}}; GROUP = {**{b: "openllm" for b in OPENLLM}, **{b: "helm" for b in HELM}}
SPECS = [("strat/mean", "random/mean", "1_design_strat/mean_vs_random/mean"), ("latent/mean", "random/mean", "2_design_latent/mean_vs_random/mean"),
         ("random/pirt", "random/mean", "3_predictor_random/pirt_vs_random/mean"), ("strat/pirt", "strat/mean", "4_predictor_strat/pirt_vs_strat/mean"),
         ("latent/pirt", "latent/mean", "5_predictor_latent/pirt_vs_latent/mean"),
         ("strat/pirt", "strat/mean", "6_interaction_strat_minus_random_predictor_effect", "random/pirt", "random/mean"),
         ("latent/pirt", "anchor/pirt", "7_ours_latent/pirt_vs_anchor/pirt"),
         ("latent/pirt", "strat/mean", "d1_descriptive_latent/pirt_vs_strat/mean"), ("anchor/pirt", "strat/mean", "d2_descriptive_anchor/pirt_vs_strat/mean"),
         ("strat/pirt", "random/mean", "d3_2x2_corner_strat/pirt_vs_random/mean")]
ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", default="results/per_case_primary.parquet"); ap.add_argument("--out", default="results/k9_full.csv")
ap.add_argument("--summary", default="results/k9_direction.csv"); ap.add_argument("--B", type=int, default=500)
a = ap.parse_args()
meths = sorted({m for s in SPECS for m in (s[0], s[1]) + tuple(s[3:])})
pc = pd.read_parquet(a.inp, columns=["benchmark", "regime", "method", "n_over_N", "draw", "split", "target_id", "family_id", "true_acc", "pred_acc"], filters=[("method", "in", meths)])
assert set(pc.method.unique()) == set(meths), set(meths) - set(pc.method.unique())
d = P.paired_double(pc, SPECS, ROLE, GROUP, B=a.B)
d = d[(d.benchmark != "pooled") | (d.group == "all")].copy()
d["set"] = np.where(d.role == "confirm", "confirmation (9 benchmarks; name-based regime: 4)", "development (4 benchmarks; chose the frozen estimator, not independent)")
d["cell"] = np.where(d.benchmark == "pooled", "pooled", "benchmark")
d["kind"] = np.where(d.contrast.str.startswith("d"), "descriptive (changes design and estimator together)", "fixed design or estimator")
cols = ["set", "role", "kind", "contrast", "regime", "n_over_N", "cell", "benchmark", "estimate", "lo", "hi", "se", "k_benchmarks", "n_eff_targets", "n_families", "n_targets", "status", "tau2"]
d = d[cols].sort_values(["role", "contrast", "regime", "n_over_N", "cell", "benchmark"], ascending=[False, True, True, True, False, True])
# assertions: every pooled cell present for every contrast x regime x budget; the name-based regime only with the OpenLLM benchmarks
Pl = d[d.cell == "pooled"]; Bn = d[d.cell == "benchmark"]
exp = len(SPECS) * 4 * 3
for r in ("confirm", "dev"):
    assert len(Pl[Pl.role == r]) == exp, (r, len(Pl[Pl.role == r]), exp)
assert d[["role", "contrast", "regime", "n_over_N", "cell", "benchmark"]].duplicated().sum() == 0
assert d[["estimate", "lo", "hi"]].notna().all().all() and (d.hi >= d.lo).all()
assert set(Bn[Bn.regime == "family_name"].benchmark) <= set(OPENLLM)
d.to_csv(a.out, index=False)
nfix = sum(not s[2].startswith("d") for s in SPECS)
print(f"pooled cells looked at: {len(Pl[Pl.role=='confirm'])} confirmation ({nfix} fixed contrasts x 4 regimes x 3 budgets = {nfix*12}, + {len(SPECS)-nfix} descriptive contrasts x 12) and {len(Pl[Pl.role=='dev'])} development;",
      f"per-benchmark cells: {len(Bn[Bn.role=='confirm'])} + {len(Bn[Bn.role=='dev'])}")
w = Pl.pivot_table(index=["contrast", "regime", "n_over_N"], columns="role", values=["estimate", "lo", "hi", "k_benchmarks", "status"], aggfunc="first")
w.columns = [f"{x}_{y}" for x, y in w.columns]; w = w.reset_index()
w["same_sign"] = np.sign(w.estimate_confirm) == np.sign(w.estimate_dev)
w["confirm_excludes_0"] = (w.lo_confirm > 0) | (w.hi_confirm < 0); w["dev_excludes_0"] = (w.lo_dev > 0) | (w.hi_dev < 0)
w.to_csv(a.summary, index=False)
print("cells with same sign in development and confirmation:", int(w.same_sign.sum()), "of", len(w))
for c, g in w.groupby("contrast"):
    print(c, "same sign", int(g.same_sign.sum()), "/", len(g), "| confirmation excludes 0:", int(g.confirm_excludes_0.sum()), "| development excludes 0:", int(g.dev_excludes_0.sum()))
m = Bn[Bn.role == "confirm"].merge(Pl[Pl.role == "confirm"][["contrast", "regime", "n_over_N", "estimate"]], on=["contrast", "regime", "n_over_N"], suffixes=("", "_pooled"))
m["agree"] = np.sign(m.estimate) == np.sign(m.estimate_pooled)
print(m.groupby("contrast").agree.agg(["mean", "size"]).round(2))
