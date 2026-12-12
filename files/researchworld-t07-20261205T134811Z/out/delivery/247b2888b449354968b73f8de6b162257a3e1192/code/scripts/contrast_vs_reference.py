"""Paired contrasts of the frozen `ours` (and the frozen published baseline) against reference methods, from the per-case file:
log ratio of MAE on the same targets, pooled over benchmarks. Decomposes the gain over random items into the part due to the design
(stratified sampling, plain mean) and the part due to the model-based predictor, and compares the frozen methods with simple baselines.
python code/scripts/contrast_vs_reference.py [--in results/per_case.parquet] [--freeze results/freeze.json] [--out results/contrast_vs_reference.csv]"""
import argparse, json, os, sys
import pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fewitems import pool as P
from fewitems.data import DEV, CONFIRM, OPENLLM, HELM

ap = argparse.ArgumentParser()
ap.add_argument("--in", dest="inp", default="results/per_case.parquet"); ap.add_argument("--freeze", default="results/freeze.json")
ap.add_argument("--out", default="results/contrast_vs_reference.csv"); ap.add_argument("--B", type=int, default=200)
a = ap.parse_args()
fz = json.load(open(a.freeze)); ours, pub = fz["ours"], fz["published"]
ROLE = {**{b: "dev" for b in DEV}, **{b: "confirm" for b in CONFIRM}}; GROUP = {**{b: "openllm" for b in OPENLLM}, **{b: "helm" for b in HELM}}
od, oe = ours.split("/")
PAIRS = [(ours, "strat/mean", "ours vs stratified design, plain mean"), (ours, f"{od}/mean", "ours vs same design, plain mean (predictor effect)"),
         (ours, f"random/{oe}", "ours vs random design, same predictor (design effect)"), (ours, pub, "ours vs published baseline"),
         (ours, "random/diff_naive", "ours vs in-sample residual (difference estimator), random design"), (ours, "random/ridge", "ours vs ridge assessor, random design"),
         (pub, "strat/mean", "published vs stratified design, plain mean"), ("strat/mean", "random/mean", "stratified design, plain mean vs random items")]
pc = pd.read_parquet(a.inp, columns=["benchmark", "regime", "method", "n_over_N", "draw", "split", "target_id", "family_id", "true_acc", "pred_acc"],
                     filters=[("method", "in", sorted({m for p in PAIRS for m in p[:2]}))])
out = P.paired_contrasts(pc, PAIRS, ROLE, GROUP, B=a.B)
out.to_csv(a.out, index=False); print(len(out), "rows ->", a.out)
