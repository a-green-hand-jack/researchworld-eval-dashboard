"""Protocol R split (experiment-repo#6, item 1): adequate fraction of each protocol-R run against the attribution of its OWN K=100 background
(phi_own, run/ownbg.py: sampler part only) beside the one against the K_ref=1000 reference phi*_R (sampler + reference error). Same criterion,
bootstrap and verdict rule as cell_summary.csv; same first N instances for both columns.
usage: analyze_ownbg.py [OUT_DIR] [RESULT_DIR]  -> ownbg_summary.csv (one row per dataset x model x explainer x R budget)
Not available for the German MLP (d = 20, 2^20 coalitions per run)."""
import sys, os, glob; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
import analysis as A, cellstats as C

out = sys.argv[1] if len(sys.argv) > 1 else A.OUT
resdir = sys.argv[2] if len(sys.argv) > 2 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
rows = []
for f in sorted(glob.glob(os.path.join(out, "ownbg", "*.npz"))):
    z = np.load(f); name = os.path.basename(f)[:-4]
    dn = "german_oh" if name.startswith("german_oh_") else name.split("_")[0]
    mn, ex = name[len(dn) + 1:].split("_", 1)
    rec = A.load_setup(dn, mn, out); R = A.load_runs(dn, mn, ex, "R", out)
    n = z["phi_own"].shape[0]; assert np.array_equal(z["grid"], R["grid"]) and np.array_equal(R["inst"][:n], z["inst"])
    phi, own, star, strat = R["phi"][:n], z["phi_own"].astype(float), rec["phiR"][R["inst"][:n]], rec["stratum"][R["inst"][:n]]
    ok = np.isfinite(star).all(1) & np.isfinite(own).all((1, 2, 3))
    # same shape as the stored grid: per run its own reference (n, G, R, d)
    import metrics as M
    res_own = M.all_vs_ref(phi[ok], own[ok]); adq_own = M.adequate_flags(res_own["cap3"], res_own["sign_err"], A.CAP_THR)
    res_star = A.run_metrics(phi[ok], star[ok])
    s = strat[ok]; kind = rec["kindR"]
    # the target's own spread: how far the own-background game is from the K_ref reference (rel-L2 of phi_own to phi*_R), mean over runs
    shift = np.linalg.norm(own[ok] - star[ok][:, None, None, :], axis=-1) / np.linalg.norm(star[ok], axis=-1)[:, None, None]
    for bi, m in enumerate(z["grid"]):
        pown = adq_own[:, bi].mean(-1); pstar = res_star["adequate"][:, bi].mean(-1)
        fo, lo_o, hi_o, vo = C.frac_ci(pown >= 0.90 - 1e-9, s, seed=bi)
        fs, lo_s, hi_s, vs = C.frac_ci(pstar >= 0.90 - 1e-9, s, seed=bi)
        rows.append(dict(dataset=dn, model=mn, explainer=ex, m=int(m), rows_B=float(R["rows"][:n][ok][:, bi].mean()), d=phi.shape[-1], n_inst=int(ok.sum()),
                         frac_adequate_own=fo, ci_lo_own=lo_o, ci_hi_own=hi_o, verdict_own=vo,
                         frac_adequate_ref=fs, ci_lo_ref=lo_s, ci_hi_ref=hi_s, verdict_ref=vs,
                         mean_1mcap3_own=float((1 - res_own["cap3"][:, bi]).mean()), mean_1mcap3_ref=float((1 - res_star["cap3"][:, bi]).mean()),
                         median_relL2_own=float(np.median(res_own["rel_l2"][:, bi])), median_relL2_ref=float(np.median(res_star["rel_l2"][:, bi])),
                         mean_relL2_own_vs_ref=float(shift[:, bi].mean()), ref_kind=kind))
df = pd.DataFrame(rows).sort_values(["dataset", "model", "explainer", "m"])
df.to_csv(os.path.join(resdir, "ownbg_summary.csv"), index=False)
print(df[["dataset", "model", "explainer", "m", "frac_adequate_own", "verdict_own", "frac_adequate_ref", "verdict_ref", "mean_relL2_own_vs_ref"]].round(3).to_string())
