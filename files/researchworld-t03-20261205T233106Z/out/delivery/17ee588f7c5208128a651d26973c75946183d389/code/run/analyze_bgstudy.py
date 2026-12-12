"""Claim C5b (background sampling): the part of the instability of an attribution that comes from the choice of the K background rows.
usage: analyze_bgstudy.py [OUT_DIR] [RESULT_DIR]   -> bgstudy_summary.csv
Input: $OUT/bgstudy/<dataset>_<model>.npz, phi (n_K=4, 20 draws, n_inst, d) = exact (or converged) Shapley values of the same game under 20
independent K-row backgrounds, K in {10, 50, 100, 500}, for the first N prepared instances.
Per (dataset, model, K): the draws play the role of 'runs' (same criterion as the explainer runs: Cap_3 >= 0.95 and no material sign error)
  vs_stored_R      each draw against phi*_R of the setup (K_ref background: 1000 rows, 300 for German MLP)
  vs_draw_mean     each draw against the mean over the 20 draws (the K-background's own centre)
rel_l2 = mean over instances and draws of ||phi_draw - ref|| / ||ref||; frac_adequate = share of instances with >= 90 % of draws adequate (stratified
percentile bootstrap CI, 2000 draws, over instances); pair_rel_l2 = mean relative L2 distance between two different draws."""
import sys, os, glob; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
import analysis as A

out = sys.argv[1] if len(sys.argv) > 1 else A.OUT
resdir = sys.argv[2] if len(sys.argv) > 2 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
os.makedirs(resdir, exist_ok=True)
rows = []
for f in sorted(glob.glob(os.path.join(out, "bgstudy", "*.npz"))):
    dn, mn = os.path.basename(f)[:-4].rsplit("_", 1)
    if dn.endswith("_oh"): pass
    z = np.load(f); phi, Ks = z["phi"], z["Ks"]
    rec = A.load_setup(dn, mn, out)
    n = phi.shape[2]; strat = rec["stratum"][:n]
    refs = {"vs_stored_R": rec["phiR"][:n]}
    for ki, K in enumerate(Ks):
        P = phi[ki].transpose(1, 0, 2)[:, None]                # (n,1,draws,d)
        for name in ("vs_stored_R", "vs_draw_mean"):
            ref = refs["vs_stored_R"] if name == "vs_stored_R" else P[:, 0].mean(1)
            ok = np.isfinite(ref).all(1)
            res = A.run_metrics(P[ok], ref[ok])
            adq = res["adequate"][:, 0].mean(-1) >= 0.90 - 1e-9
            lo, hi = A.boot_strat(adq.astype(float), strat[ok], seed=int(K))
            D = P[ok, 0]; nrm = np.linalg.norm(D.mean(1), axis=1)
            pair = np.linalg.norm(D[:, :10] - D[:, 10:20], axis=-1).mean(1) / np.maximum(nrm, 1e-300)
            rows.append(dict(dataset=dn, model=mn, K=int(K), reference=name, n_inst=int(ok.sum()), n_draws=phi.shape[1], d=phi.shape[3],
                             ref_kind=str(z["kind"]), rel_l2=float(res["rel_l2"][:, 0].mean()), cap3=float(res["cap3"][:, 0].mean()),
                             sign_err=float(res["sign_err"][:, 0].mean()), frac_adequate=float(adq.mean()), ci_lo=lo, ci_hi=hi,
                             verdict=A.verdict(lo, hi), pair_rel_l2=float(pair.mean())))
pd.DataFrame(rows).to_csv(os.path.join(resdir, "bgstudy_summary.csv"), index=False)
print("bgstudy summary:", len(rows), "rows")
