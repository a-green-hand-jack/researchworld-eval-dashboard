"""E7 context ratio (DESIGN 7.2). usage: e7_summary.py -> results/e7_context_ratio.csv
Per cell (dataset, model) and estimator in {ks, ks_cl, perm}, budget index j in {0, -3}: sigma2_exp = mean over repeats and features of
(phi_hat - phi*)^2 per instance (first 50 population instances); sigma2_refit = mean over features of the variance (ddof=1) of the exact phi* over
5 bootstrap-refit models. ratio = mean(sigma2_exp)/mean(sigma2_refit) with instance-bootstrap 95% CI (2000 resamples);
share_reversed = share of instances with sigma2_exp > sigma2_refit (+ CI). Library-default KernelSHAP (exact for d<=11) has sigma2_exp = 0 and is not a row."""
import os, glob
import numpy as np, pandas as pd

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results")
N = 50
rows = []
# German refits were computed in instance shards (scripts/e7_refit.py LO HI, on the cluster): merge complete sets into one file per cell
for cell in sorted({os.path.basename(f).rsplit("_", 2)[0] for f in glob.glob(f"{WORK}/e7/shards/*.npz")}):
    fs = sorted(glob.glob(f"{WORK}/e7/shards/{cell}_*_*.npz"), key=lambda f: int(f.split("_")[-2]))
    zs = [np.load(f) for f in fs]
    if [int(z["lo"]) for z in zs] != [0] + [int(z["hi"]) for z in zs[:-1]] or int(zs[-1]["hi"]) != N:
        print("incomplete shards, cell skipped:", cell); continue
    assert all(np.allclose(zs[0]["test_auc"], z["test_auc"]) for z in zs), "refit models differ between shards"
    np.savez(f"{WORK}/e7/{cell}.npz", PHI_refit=np.concatenate([z["PHI_refit"] for z in zs], axis=1), test_auc=zs[0]["test_auc"], seconds=sum(float(z["seconds"]) for z in zs))
for f in sorted(glob.glob(f"{WORK}/e7/*.npz")):
    cell = os.path.basename(f)[:-4]; ds, kind = cell.split("_")
    r = np.load(f); PR = r["PHI_refit"][:, :N]                       # (5, N, d)
    s2_refit = PR.var(axis=0, ddof=1).mean(-1)                       # (N,)
    z = np.load(f"{WORK}/runs/{cell}.npz"); PHI = z["PHI"][:N]; budgets = z["budgets"]
    rng = np.random.default_rng(2024); bi = rng.integers(0, N, size=(2000, N))
    for e in ("ks", "ks_cl", "perm"):
        for jb in (6, 3):   # budget index of j=0 (6) and j=-3 (3)
            phi = z[f"{e}_phi"][:N, :, jb].astype(np.float64)        # (N, R, d)
            if np.isnan(phi).any():
                continue
            s2_exp = ((phi - PHI[:, None, :]) ** 2).mean((1, 2))
            ratio = s2_exp.mean() / s2_refit.mean()
            rb = s2_exp[bi].mean(1) / s2_refit[bi].mean(1)
            rev = s2_exp > s2_refit; rvb = rev[bi].mean(1)
            rows.append(dict(dataset=ds, model=kind, estimator=e, budget=int(budgets[jb]), is_default=bool(jb == 6), n_instances=N, n_refits=5,
                             sigma2_exp_mean=s2_exp.mean(), sigma2_refit_mean=s2_refit.mean(), ratio=ratio,
                             ratio_lo=np.percentile(rb, 2.5), ratio_hi=np.percentile(rb, 97.5),
                             share_reversed=rev.mean(), share_reversed_lo=np.percentile(rvb, 2.5), share_reversed_hi=np.percentile(rvb, 97.5),
                             refit_test_auc_mean=float(r["test_auc"].mean()), refit_test_auc_sd=float(r["test_auc"].std(ddof=1))))
df = pd.DataFrame(rows); df.to_csv(f"{OUT}/e7_context_ratio.csv", index=False)
pd.set_option("display.width", 220)
print(df.query("is_default")[["dataset", "model", "estimator", "ratio", "ratio_lo", "ratio_hi", "share_reversed", "refit_test_auc_mean"]].round(3).to_string())
