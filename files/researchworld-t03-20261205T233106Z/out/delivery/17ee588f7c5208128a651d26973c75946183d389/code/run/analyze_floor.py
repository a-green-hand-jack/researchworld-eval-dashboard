"""Claim C5 (materiality): explainer-noise loss vs retrain-seed loss at equal accuracy, per cell, at the default budget.
usage: analyze_floor.py [OUT_DIR] [RESULT_DIR]   -> floor_summary.csv, floor_instances.csv.gz"""
import sys, os, glob; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
import analysis as A, metrics as M

out = sys.argv[1] if len(sys.argv) > 1 else A.OUT
resdir = sys.argv[2] if len(sys.argv) > 2 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
os.makedirs(resdir, exist_ok=True)
EPS = 0.01
rows, inst_rows = [], []
cells = sorted({tuple(os.path.basename(f)[:-4].split("_")[:2]) for f in glob.glob(os.path.join(out, "seedfloor", "*.npz"))})
for dn, mn in cells:
    rec = A.load_setup(dn, mn, out)
    fs = sorted(glob.glob(os.path.join(out, "seedfloor", f"{dn}_{mn}_*.npz")))
    S = [np.load(f) for f in fs]
    aucs = np.array([float(s["auc"]) for s in S])
    keep = [s for s, a in zip(S, aucs) if abs(a - rec["auc"]) <= EPS]
    n = keep[0]["phi"].shape[0] if keep else 0
    base = dict(dataset=dn, model=mn, n_seed_models=len(S), n_equal_acc=len(keep), primary_auc=rec["auc"],
                auc_min=aucs.min(), auc_max=aucs.max(), n_inst=n, ref_kind=str(keep[0]["kind"]) if keep else "")
    if len(keep) < 2:
        rows.append(dict(base, note="fewer than 2 equal-accuracy seeds")); continue
    # reference attributions of the equal-accuracy models, including the primary model (seed 0, full train set)
    phis = np.stack([rec["phiF"][:n]] + [s["phi"] for s in keep])           # (S+1, n, d)
    probs = np.stack([rec["prob"][:n]] + [s["prob"] for s in keep])
    cls = probs > 0.5
    ns = phis.shape[0]
    a_idx, b_idx = np.where(~np.eye(ns, dtype=bool))
    loss_pair = 1 - M.cap_k(phis[a_idx], phis[b_idx], 3)                     # (pairs, n): phi_a as estimate of phi_b
    top1_pair = M.top1_agree(phis[a_idx], phis[b_idx])
    same = (cls[a_idx] == cls[b_idx])
    seed_loss = loss_pair.mean(0)
    seed_loss_same = np.array([loss_pair[same[:, i], i].mean() if same[:, i].any() else np.nan for i in range(n)])
    for ex in ("shap_default", "shap_l1off"):
        R = A.load_runs(dn, mn, ex, "F", out)
        if R is None: continue
        nn = min(n, R["phi"].shape[0])
        di = len(R["grid"]) - 1
        noise = (1 - M.cap_k(R["phi"][:nn, di], rec["phiF"][:nn, None, :], 3)).mean(1)   # per instance, mean over R
        # seed x explainer: single run on model a (floor runs) vs phi* of another model b
        runs_a = np.stack([rec["phiF"][:nn] * np.nan] + [s["run_" + ex][:nn] for s in keep])
        # primary model's runs: first repeat at the default budget
        runs_a[0] = R["phi"][:nn, di, 0]
        sx = 1 - M.cap_k(runs_a[a_idx][:, :nn], phis[b_idx][:, :nn], 3)
        seedxex = sx.mean(0)
        le = noise <= seed_loss[:nn] + 1e-12
        # noise at the common budget m = 128 (a grid point of every cell; the default of d<=10 enumerates, so noise there is ~0)
        g128 = np.where(R["grid"] == 128)[0]
        if len(g128):
            noise128 = (1 - M.cap_k(R["phi"][:nn, g128[0]], rec["phiF"][:nn, None, :], 3)).mean(1)
            le128 = noise128 <= seed_loss[:nn] + 1e-12
        else:
            noise128 = np.full(nn, np.nan); le128 = np.full(nn, np.nan)
        thr = np.percentile(noise, 90)
        tail = noise >= thr
        lo, hi = A.boot_ci(le.astype(float)[:, None], seed=1)[:, 0]
        lo128, hi128 = A.boot_ci(le128.astype(float)[:, None], seed=1)[:, 0] if len(g128) else (np.nan, np.nan)
        rows.append(dict(base, explainer=ex, m_default=int(R["grid"][di]), n_inst_used=nn, mean_noise_loss=noise.mean(), m_common=128, mean_noise_loss_m128=noise128.mean(),
                         share_noise_le_floor_m128=le128.mean(), ci_lo_m128=lo128, ci_hi_m128=hi128,
                         mean_seed_loss=seed_loss[:nn].mean(), mean_seed_loss_same_class=np.nanmean(seed_loss_same[:nn]),
                         mean_seed_x_explainer_loss=seedxex.mean(), share_noise_le_floor=le.mean(), ci_lo=lo, ci_hi=hi,
                         share_noise_le_floor_tail10=le[tail].mean() if tail.any() else np.nan,
                         share_noise_le_floor_boundary=le[rec["stratum"][:nn] == 1].mean() if (rec["stratum"][:nn] == 1).any() else np.nan,
                         exact_top1_agree_across_seeds=top1_pair[:, :nn].mean(), note=""))
        for i in range(nn):
            inst_rows.append(dict(dataset=dn, model=mn, explainer=ex, inst=i, noise_loss=noise[i], seed_loss=seed_loss[i], noise_loss_m128=noise128[i],
                                  seed_x_explainer_loss=seedxex[i]))
    print(dn, mn, "kept", len(keep), "of", len(S), flush=True)
pd.DataFrame(rows).to_csv(os.path.join(resdir, "floor_summary.csv"), index=False)
pd.DataFrame(inst_rows).to_csv(os.path.join(resdir, "floor_instances.csv.gz"), index=False)
