"""R=100/200 subset: per-instance reliability measured with many reruns of the same instance (results/raw_R200/<cell>).
Per instance and arm: r = share of the R reruns whose top-k set equals phi*'s (Clopper-Pearson interval); the instance is
  reliable at delta  if the CP lower bound >= 1-delta ("certified reliable"), unreliable if the CP upper bound < 1-delta, else undecided.
Validation of the R=20 protocol: the instance is classed reliable when r_hat >= 1-delta from R=20 reruns (disjoint blocks of 20 reruns
of the same instance); agreement with the many-rerun class, and the share of truly unreliable instances called reliable (false-reliable).
Instances were drawn stratified on phi*'s relative top-3 gap (phi* only), equal numbers per gap quintile (src/subset_R.py).
usage: python r200.py -> results/summary/r200_instances.csv, r200_summary.csv
"""
import os, sys, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from common import *
from analyze import SUM, boot_stat

RAW = os.path.join(os.path.dirname(__file__), "..", "results", "raw_R200")


def main(delta=0.05):
    inst_rows, sum_rows = [], []
    for name, path in cells(RAW):
        meta = load_meta(path); ref, kind, se_ref, fx = load_ref(path, meta["d"])
        n, R = meta["n_inst"], meta["R"]; nb_ = R // 20
        for fp in sorted(glob.glob(f"{path}/*_m*.npz")):
            arm = os.path.basename(fp)[:-4].rsplit("_m", 1)[0]
            z = np.load(fp); phi = z["phi"].astype(float)
            if np.abs(phi).sum() == 0: continue
            for k in KS:
                if k >= meta["d"]: continue
                c = run_level(phi, ref, None, k)["correct"]                      # [n,R]
                r = c.mean(1); nc = c.sum(1).astype(int)
                cp = np.array([clopper_pearson(int(x), R) for x in nc])
                cls = np.where(cp[:, 0] >= 1 - delta, "reliable", np.where(cp[:, 1] < 1 - delta, "unreliable", "undecided"))
                gap = ref_gap(ref, k) / (np.abs(ref).max(1) + 1e-12)
                inst_rows += [dict(cell=name, explainer=arm, k=k, instance_id=meta["inst"][i], R=R, r=r[i], cp_lo=cp[i, 0], cp_hi=cp[i, 1],
                                   cls=cls[i], gap_rel=gap[i], gap_stratum=int(i // (n // meta.get("strata", 5)))) for i in range(n)]
                truth = r >= 1 - delta                                           # many-rerun class, point estimate
                agree, falserel, falseun = [], [], []
                for b in range(nb_):
                    r20 = c[:, 20 * b:20 * (b + 1)].mean(1) >= 1 - delta
                    agree.append((r20 == truth).mean())
                    falserel.append((r20 & ~truth).sum() / max((~truth).sum(), 1) if (~truth).any() else np.nan)
                    falseun.append((~r20 & truth).sum() / max(truth.sum(), 1) if truth.any() else np.nan)
                lo, hi = boot_stat(lambda i: (r[i] >= 1 - delta).mean(), n, B=2000)
                sum_rows.append(dict(cell=name, d=meta["d"], explainer=arm, k=k, n_inst=n, R=R, delta=delta,
                                     share_reliable_point=truth.mean(), share_reliable_point_lo=lo, share_reliable_point_hi=hi,
                                     n_certified_reliable=int((cls == "reliable").sum()), n_certified_unreliable=int((cls == "unreliable").sum()),
                                     n_undecided=int((cls == "undecided").sum()), r_q10=np.quantile(r, .1), r_med=np.median(r),
                                     mean_r=r.mean(), n_blocks20=nb_, agree_R20=np.mean(agree), agree_R20_min=np.min(agree),
                                     false_reliable_R20=np.nanmean(falserel) if np.isfinite(falserel).any() else np.nan,
                                     false_unreliable_R20=np.nanmean(falseun) if np.isfinite(falseun).any() else np.nan))
    pd.DataFrame(inst_rows).to_csv(f"{SUM}/r200_instances.csv", index=False)
    pd.DataFrame(sum_rows).to_csv(f"{SUM}/r200_summary.csv", index=False)
    print(len(inst_rows), len(sum_rows))


if __name__ == "__main__":
    main()
