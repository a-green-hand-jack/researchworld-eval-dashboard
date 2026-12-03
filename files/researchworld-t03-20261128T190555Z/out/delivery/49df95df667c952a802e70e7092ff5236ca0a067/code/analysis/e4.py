"""E4 yardstick (C3): per-instance disagreement of the top-k set from three sources, at the shipped default budget.

d_est : 1 - pairwise agreement of the R=20 estimator reruns (grid cell, default budget; arms covK, shapP, shapK and the shipped shapKdef)
d_bg  : same quantity for phi*(x; B_r) over R_bg fresh background draws of the same size (model fixed)
d_re  : same for phi*(x; B, f_s) over retrained models f_s (background fixed); models whose test AUC is more than auc_tol below
        seed 0's are dropped (equal-accuracy filter fixed before the runs); retrain variation includes real model change
Read from results/raw_floor/<dataset>_<model>_{bg,retrain}.npz written by src/noise_floor.py. The floors use exact phi* (d<=16) or a
mean of two 1500-permutation runs (d=20; its estimation noise is inside d_bg/d_re, which makes the floors conservative).
Also reported: rms pairwise L2 distance between phi vectors relative to ||mean phi|| (l2 columns).
Paired per-instance differences (d_re - d_est etc.) carry percentile bootstrap CIs over instances.
usage: python e4.py   -> results/summary/e4_floors.csv, e4_paired.csv
"""
import os, sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from analyze import SUM

FL = os.path.join(os.path.dirname(__file__), "..", "results", "raw_floor")


def disagree(phi, k):
    return 1 - pair_agree(ranks(phi)[0] < k)


def rms_l2(phi):
    var = phi.var(1, ddof=1).sum(-1)
    return np.sqrt(2 * var) / (np.linalg.norm(phi.mean(1), axis=-1) + 1e-12)


def main():
    D = pd.read_parquet(f"{SUM}/inst_stats.parquet"); D["explainer"] = D["explainer"].astype(str)
    rows, paired, longr = [], [], []
    for fp in sorted(glob.glob(f"{FL}/*_bg.npz")):
        base = os.path.basename(fp)[:-7]                       # <dataset>_<model>
        rp = fp.replace("_bg.npz", "_retrain.npz")
        for mode, f_ in (("bg", fp), ("retrain", rp)):
            pass
        if not os.path.exists(rp): continue
        ds, mo = base.rsplit("_", 1)
        zb, zr = np.load(fp, allow_pickle=True), np.load(rp, allow_pickle=True)
        cell = f"{ds}_{mo}_s0"
        d = int(zb["d"]); inst = list(zb["inst"])
        auc = zr["auc"]; keep = auc >= float(zr["auc0"]) - 0.01
        phi_b, phi_r = zb["phi"].astype(float), zr["phi"].astype(float)
        if keep.sum() < 3:
            print("skipped (fewer than 3 retrained models within the AUC filter):", base, int(keep.sum())); continue
        phi_r = phi_r[:, keep]
        if cell not in set(D["cell"]):
            # no grid cell (so no estimator reruns): background and retrain floors only
            for k in KS:
                if k >= d: continue
                db, dr = disagree(phi_b, k), disagree(phi_r, k)
                rows.append(dict(dataset=ds, d=d, model=mo, explainer="none", k=k, n_inst=len(inst), R_bg=phi_b.shape[1], R_retrain_kept=int(keep.sum()),
                                 R_retrain=len(keep), phi_star="exact" if bool(zb["exact"]) else f"perm{int(zb['perms'])}x2",
                                 d_est=np.nan, d_bg=db.mean(), d_re=dr.mean()))
                m, lo, hi = boot_mean(dr - db, seed=11)
                paired.append(dict(dataset=ds, d=d, model=mo, explainer="none", k=k, contrast="re_minus_bg", n_inst=len(inst), mean_diff=m, lo=lo, hi=hi,
                                   share_first_larger=float((dr > db).mean()), share_equal=float((dr == db).mean())))
            continue
        meta = load_meta(f"{os.path.dirname(__file__)}/../results/raw/{cell}")
        for k in KS:
            if k >= d: continue
            db, dr = disagree(phi_b, k), disagree(phi_r, k)
            for ex in ("covK", "shapP", "shapK", "shapKdef"):
                g = D[(D.cell == cell) & (D.explainer == ex) & (D.k == k) & (D.budget_mult == 1.0)].set_index("instance_id")
                if len(g) == 0: continue
                g = g.loc[[i for i in inst if i in g.index]]
                sel = [inst.index(i) for i in g.index]
                de = 1 - g["agree_pair"].to_numpy()
                row = dict(dataset=ds, d=d, model=mo, explainer=ex, k=k, n_inst=len(g), R_bg=phi_b.shape[1], R_retrain_kept=int(keep.sum()),
                           R_retrain=len(keep), phi_star="exact" if bool(zb["exact"]) else f"perm{int(zb['perms'])}x2",
                           d_est=de.mean(), d_bg=db[sel].mean(), d_re=dr[sel].mean())
                for nm, a, b in (("re_minus_est", dr[sel], de), ("bg_minus_est", db[sel], de), ("re_minus_bg", dr[sel], db[sel])):
                    m, lo, hi = boot_mean(a - b, seed=11)
                    paired.append(dict(dataset=ds, d=d, model=mo, explainer=ex, k=k, contrast=nm, n_inst=len(g), mean_diff=m, lo=lo, hi=hi,
                                       share_first_larger=float((a > b).mean()), share_equal=float((a == b).mean())))
                if k == 3:
                    row.update(l2_bg=float(np.median(rms_l2(phi_b)[sel])), l2_re=float(np.median(rms_l2(phi_r)[sel])))
                rows.append(row)
                base = dict(dataset=ds, d=d, model=mo, model_seed=0, k=k, explainer=ex)
                for i, iid in enumerate(g.index):
                    j = sel[i]
                    longr += [dict(base, instance_id=int(iid), source="rerun", disagreement=de[i], paired_diff_vs_rerun=np.nan),
                              dict(base, instance_id=int(iid), source="background", disagreement=db[j], paired_diff_vs_rerun=db[j] - de[i]),
                              dict(base, instance_id=int(iid), source="retrain", disagreement=dr[j], paired_diff_vs_rerun=dr[j] - de[i])]
    pd.DataFrame(longr).to_csv(f"{SUM}/e4_yardstick.csv", index=False)
    pd.DataFrame(rows).to_csv(f"{SUM}/e4_floors.csv", index=False)
    pd.DataFrame(paired).to_csv(f"{SUM}/e4_paired.csv", index=False)
    print(len(rows), "floor rows;", len(paired), "paired rows")


if __name__ == "__main__":
    main()
