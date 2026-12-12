"""E4 step 2 (pre-registration of predictions): from results/e4_predictors.csv (full-pool out-of-fold quantities) and the
pool files data/e4/pools/*.npz write results/e4_predictions.csv = for every (constructed predictor, learner, cell):
  predicted_ratio_vs_ppipp   width ratio efficient/PPI++(shipped, clipped) before any cost of learning (sqrt of variance ratio)
  predicted_ratio_vs_free    same against unclipped PPI++
  ratio_learned_pred         width ratio cross-fitted pooled learner / shipped PPI++ INCLUDING the first-order cost of learning
                             (idea-repo constants: tau, kappa3, q_eff from the pool sandwich, src/idea_constants.py)
Must be committed BEFORE any E4 interval run.
Units: sigma^2 of the learner's information set: spline = f only (7-dof cubic spline, q=6 non-constant terms); add = spline + linear X.
a = V_r/sigma^2 from out-of-fold fits (clipped at 0 for the prediction); constants from the full-pool fit with
Var(Y|Z) = the same basis fitted to out-of-fold squared residuals (floored at 1e-3 of their mean).
Usage: python3 scripts/e4_predict.py"""
import sys, os, csv
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from src import theory as T, learners as Ln, idea_constants as C

CELLS = [(100, 300), (100, 1000), (300, 900), (300, 3000), (1000, 3000), (1000, 10000)]
K = 5; PHI = (K - 1) / K


def constants_for(Y, Zp, kind):
    Z = Zp if kind == "add" else Zp[:, :1]
    L = Ln.LinearBasis(kind).prepare(Z)
    Bm = L.B(Z)
    g = Bm @ L.fit(Z, Y)
    e2 = T.oof_sq_err("add" if kind == "add" else "spline3", Z, Y)
    cv = L.fit(Z, e2); v = np.maximum(Bm @ cv, 1e-3 * e2.mean())
    f = np.clip(Zp[:, 0], L.lo, L.hi)
    psi = Bm[:, 1:]
    keep = psi.std(0) > 0
    return C.constants(f, g, v, np.ones(len(Y)) / len(Y), psi[:, keep])


rows = []
for r in csv.DictReader(open("results/e4_predictors.csv")):
    M = int(r["M"]); a_s, a_x = float(r["Vr_over_sigma2_spline3"]), float(r["Vr_over_sigma2_add3"])
    s2_s, beta, Vf = float(r["sigma2_spline3"]), float(r["beta"]), float(r["Vf"])
    mse_aff = s2_s * (1 + a_s); s2_x = mse_aff / (1 + a_x)
    d = np.load(f"data/e4/pools/{r['name']}.npz"); Y = d["Y"].astype(float); Zp = np.column_stack([d["f"], d["X"]]).astype(float)
    for L, a, s2 in (("spline", a_s, s2_s), ("add", a_x, s2_x)):
        c = constants_for(Y, Zp, "add" if L == "add" else "spline")
        for n, N in CELLS:
            if n + N > 0.25 * M: continue
            p = T.predicted_ratio(a, beta, Vf / s2, n, N)
            rr = N / n
            # learned estimator and shipped PPI++ in sigma^2 units of the constants (sigma2 = E Var(Y|Z))
            bb = c["beta"]; vfs = c["V_f"] / c["sigma2"]
            # relative variances in units sigma^2/n (Brief rev 8): n * absolute variance
            var_ppi = T.variances(max(c["rho"], 0.0), None, bb, vfs, n, N)
            lam_star = bb * N / (n + N); clipped = lam_star > 1 or lam_star < 0
            v_ppi = n * var_ppi["ppipp"] + (0 if clipped else (c["tau"] * rr / (1 + rr) + 2 * c["kappa3"] * rr**2 / (1 + rr) ** 2) / n)
            kap = rr * (1 + rr / PHI) / (1 + rr) ** 2
            v_learn = 1 + (max(c["rho"], 0.0) + c["B"]) / (1 + rr) + c["q_eff"] * kap / n
            rows.append(dict(name=r["name"], pool=r["pool"], predictor=r["predictor"], distortion=r["distortion"], M=M, n=n, N=N,
                             learner=L, a=a, beta=beta, Vf_over_sigma2=Vf / s2,
                             predicted_ratio_vs_ppipp=p["ratio_vs_ppipp"], predicted_ratio_vs_free=p["ratio_vs_free"],
                             rho_const=c["rho"], tau=c["tau"], kappa3=c["kappa3"], q_eff=c["q_eff"], ppipp_clip_binds=int(clipped),
                             ratio_learned_pred=float(np.sqrt(v_learn / v_ppi))))
with open("results/e4_predictions.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "rows")
