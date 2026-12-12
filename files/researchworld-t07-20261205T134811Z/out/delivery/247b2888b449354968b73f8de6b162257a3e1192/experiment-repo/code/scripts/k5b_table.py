"""K5b (post hoc, descriptive; not in the freeze): pair accuracy of a method minus pair accuracy of random items + plain mean, restricted to target pairs whose true gap is
near the SRS noise level (band 0.5-1.5 in units of sqrt(2) x SRS sd at the budget; sensitivity bands 0.5-1, 1-1.5, 0.5-2 and the frozen-type 'above 1'), with intervals that resample target
families (jointly for both methods) and subset draws (independently per method), pooled over benchmarks with >= 100 band pairs (Hartung-Knapp), on the 9 confirmation benchmarks and,
labelled development / not independent, on the 4 development benchmarks. From the per-case file (no new run). Check: the point estimate reproduces the pair accuracies in
results/pairwise_by_benchmark.csv for the bins 0.5-1 and 1-1.5.
python code/scripts/k5b_table.py [--in results/per_case_primary.parquet] [--out results/k5b.csv]"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems import pool as P
from fewitems.data import DEV, CONFIRM, OPENLLM, HELM

ROLE = {**{b: "dev" for b in DEV}, **{b: "confirm" for b in CONFIRM}}; GROUP = {**{b: "openllm" for b in OPENLLM}, **{b: "helm" for b in HELM}}
SPECS = [("latent/pirt", "random/mean", "ours_latent/pirt_vs_random/mean"), ("strat/mean", "random/mean", "strat/mean_vs_random/mean"), ("random/pirt", "random/mean", "random/pirt_vs_random/mean"),
         ("anchor/pirt", "random/mean", "anchor/pirt_vs_random/mean"), ("latent/pirt", "anchor/pirt", "ours_vs_anchor/pirt")]
BANDS = [("near_0.5-1.5", 0.5, 1.5), ("0.5-1", 0.5, 1.0), ("1-1.5", 1.0, 1.5), ("0.5-2", 0.5, 2.0), ("above_1", 1.0, np.inf)]
ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", default="results/per_case_primary.parquet"); ap.add_argument("--out", default="results/k5b.csv")
ap.add_argument("--pw", default="results/pairwise_by_benchmark.csv"); ap.add_argument("--B", type=int, default=500)
a = ap.parse_args()
meths = sorted({m for s in SPECS for m in s[:2]})
pc = pd.read_parquet(a.inp, columns=["benchmark", "regime", "method", "n_over_N", "draw", "split", "target_id", "family_id", "true_acc", "pred_acc"], filters=[("method", "in", meths)])
assert set(pc.method.unique()) == set(meths)
pw = pd.read_csv(a.pw)
sd = pw.groupby(["benchmark", "regime", "n_over_N"]).sd_srs.agg(["min", "max"]); assert (sd["max"] - sd["min"]).max() < 1e-12, "sd_srs differs between methods"
sd_srs = {(b, r, round(f, 4)): v for (b, r, f), v in sd["min"].items()}
d = P.paired_pairacc(pc, SPECS, BANDS, sd_srs, ROLE, GROUP, B=a.B)
d = d[(d.benchmark != "pooled") | (d.group == "all")].copy()
d["set"] = np.where(d.role == "confirm", "confirmation (9 benchmarks; name-based regime: 4)", "development (4 benchmarks; not independent)")
d["cell"] = np.where(d.benchmark == "pooled", "pooled", "benchmark")
cols = ["set", "role", "contrast", "band", "gap_z_lo", "gap_z_hi", "regime", "n_over_N", "cell", "benchmark", "estimate", "lo", "hi", "se", "k_benchmarks", "n_pairs", "n_eff_targets",
        "n_families", "n_targets", "boot_valid", "acc_method", "acc_reference", "status", "tau2"]
for c in cols:
    if c not in d: d[c] = np.nan
d = d[cols].sort_values(["role", "contrast", "band", "regime", "n_over_N", "cell", "benchmark"], ascending=[False, True, True, True, True, False, True])
assert d[["role", "contrast", "band", "regime", "n_over_N", "cell", "benchmark"]].duplicated().sum() == 0
assert d.estimate.notna().all() and ((d.lo <= d.hi) | d.lo.isna()).all() and d.n_pairs.min() >= 1
# reproduction check against the stored per-benchmark pair accuracies (draw-averaged over the same pairs; bins 0.5-1 and 1-1.5 by the band's own pairs)
chk = d[(d.cell == "benchmark") & (d.band.isin(["0.5-1", "1-1.5"])) & (d.contrast == "strat/mean_vs_random/mean")]
ref = pw[pw.method.isin(["strat/mean", "random/mean"])].pivot_table(index=["benchmark", "regime", "n_over_N", "gap_z_lo", "gap_z_hi", "n_pairs"], columns="method", values="pair_acc").reset_index()
ref["ref_diff"] = ref["strat/mean"] - ref["random/mean"]
m = chk.merge(ref, left_on=["benchmark", "regime", "n_over_N", "gap_z_lo", "gap_z_hi", "n_pairs"], right_on=["benchmark", "regime", "n_over_N", "gap_z_lo", "gap_z_hi", "n_pairs"], how="left")
print("reproduction vs pairwise_by_benchmark.csv: cells", len(m), "matched", int(m.ref_diff.notna().sum()), "max |difference|", float((m.estimate - m.ref_diff).abs().max()))
assert m.ref_diff.notna().mean() > 0.95 and (m.estimate - m.ref_diff).abs().max() < 1e-6
d.to_csv(a.out, index=False)
Pl = d[d.cell == "pooled"]
print("pooled cells:", len(Pl), "| benchmark cells:", int((d.cell == "benchmark").sum()))
print(Pl[(Pl.band == "near_0.5-1.5") & (Pl.contrast != "ours_vs_anchor/pirt")].assign(t=lambda x: x.apply(lambda r: f"{r.estimate:+.3f} [{r.lo:+.3f},{r.hi:+.3f}] k={int(r.k_benchmarks)} {r.status}", axis=1))
      .pivot_table(index=["role", "contrast", "regime"], columns="n_over_N", values="t", aggfunc="first").to_string())
