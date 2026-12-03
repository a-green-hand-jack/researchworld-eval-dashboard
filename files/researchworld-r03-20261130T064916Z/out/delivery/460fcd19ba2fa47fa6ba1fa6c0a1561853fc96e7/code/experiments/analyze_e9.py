"""E9 / H1 with shrinkage (PREREG amendment 2) and the effective-rank comparison.  usage: python3 experiments/analyze_e9.py <block A|E> <out_dir>
Pass/fail (amendment 2): per (M_h, selector) the median over k of |pred - measured| / measured of RMSE <= 20%, pred = shrunk model's posterior variance x (1 + k_e/(M - k_e - 1)),
measured = RMSE of the shrunk FA on held-out models; floor test: measured MSE minus the Ky Fan floor, bootstrap CI (over held-out models) above 0 at every k.
Secondary (reported only): pred vs the measured RMSE of the argmax-rank FA; plain plug-in; shrunk without d1."""
import sys, glob, os
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from common import *

blk, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); pd.set_option("display.width", 220)
C = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"/hutian/results/e9_{blk}_*_curves.parquet"))], ignore_index=True)
R = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"/hutian/results/e9_{blk}_*_ranks.csv"))], ignore_index=True)
C = C.drop_duplicates(["split", "M_h", "kind", "name", "k", "model"]); R = R.drop_duplicates(["split", "M_h"])
print(blk, "splits", C.split.nunique(), "M_h", sorted(C.M_h.unique()))
# ---------------- curve
rows, floors = [], []
for (mh, sel), g in C[C.kind.isin(["pred_plug", "pred_shr", "pred_shr_d1", "floor", "test_fa", "test_fa_shr"]) & C.name.isin(["aopt_comp", "random"])].groupby(["M_h", "name"]):
    for k, gk in g.groupby("k"):
        r = dict(M_h=mh, selector=sel, k=k)
        for kind in ["pred_plug", "pred_shr", "pred_shr_d1", "floor"]:
            r[kind] = np.sqrt(gk[gk.kind == kind].mse.mean())
        for kind in ["test_fa", "test_fa_shr"]:
            pm = gk[gk.kind == kind].groupby("model").mse.mean(); r[kind] = np.sqrt(pm.mean())
        # floor test: per held-out model, measured shrunk-FA mse minus the split's floor (mean over the splits where the model was held out)
        a = gk[gk.kind == "test_fa_shr"].merge(gk[gk.kind == "floor"][["split", "mse"]].rename(columns={"mse": "floor"}), on="split")
        pm = (a.mse - a.floor).groupby(a.model).mean(); bt = Boot(pm.index.values, B=5000); st = bt.stat(pm.values)
        r.update(floor_gap=st["mean"], floor_lo=st["lo"], floor_hi=st["hi"], n_models=st["n"]); rows.append(r)
T = pd.DataFrame(rows)
for c in ["pred_shr_d1", "pred_shr", "pred_plug"]:
    T["gap_" + c] = (T[c] - T.test_fa_shr) / T.test_fa_shr
T["gap_d1_vs_fa"] = (T.pred_shr_d1 - T.test_fa) / T.test_fa
T.to_csv(f"{out}/e9_{blk}_curve.csv", index=False)
print(T.round(3).to_string())
S = []
for (mh, sel), g in T.groupby(["M_h", "selector"]):
    S.append(dict(M_h=mh, selector=sel, median_abs_gap_d1=g.gap_pred_shr_d1.abs().median(), median_signed_gap_d1=g.gap_pred_shr_d1.median(),
                  median_abs_gap_shr=g.gap_pred_shr.abs().median(), median_abs_gap_plug=g.gap_pred_plug.abs().median(), median_abs_gap_d1_vs_argmax_fa=g.gap_d1_vs_fa.abs().median(),
                  pass_h1=bool(g.gap_pred_shr_d1.abs().median() <= 0.20), floor_ok_all_k=bool((g.floor_lo > 0).all()), n_k=len(g)))
S = pd.DataFrame(S); S.to_csv(f"{out}/e9_{blk}_h1_summary.csv", index=False); print("\nH1 pass/fail (amendment 2):\n", S.round(3).to_string())
# ---------------- ranks
q = lambda x: pd.Series(dict(mean=x.mean(), p10=x.quantile(.1), p50=x.median(), p90=x.quantile(.9)))
rk = {c: R.groupby("M_h")[c].apply(q).unstack() for c in ["r_argmax", "r_argmax_cap10", "r_1se", "r_bbp", "r_shrink", "r_shrink_unknown_sigma"]}
RK = pd.concat(rk, names=["rank"]).round(2); RK.to_csv(f"{out}/e9_{blk}_ranks_summary.csv"); print("\nRANK summaries by M_h:\n", RK.to_string())
fr = R.groupby("M_h").apply(lambda d: pd.Series(dict(shrink_le_bbp=(d.r_shrink <= d.r_bbp).mean(), n=len(d)))); print("\nfraction r_shrink <= r_bbp:\n", fr.round(3).to_string())
TR = C[C.kind == "task_rank"]; best = []
for (mh, k), g in TR.groupby(["M_h", "k"]):
    pm = g.groupby("name").mse.mean(); b = pm.idxmin(); r1 = R[R.M_h == mh].r_1se
    best.append(dict(M_h=mh, k=k, best_fixed_rank=b, mse=pm.min(), r1se_p10=r1.quantile(.1), r1se_p90=r1.quantile(.9), inside=bool(r1.quantile(.1) <= int(b[4:]) <= r1.quantile(.9))))
BF = pd.DataFrame(best); BF.to_csv(f"{out}/e9_{blk}_task_optimal_rank.csv", index=False); print("\ntask-optimal fixed rank vs 1-SE rank spread:\n", BF.round(3).to_string())
