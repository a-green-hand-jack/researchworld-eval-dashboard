"""Claim C1 (validity of the references and of the estimators' targets). usage: analyze_validation.py [OUT_DIR] [RESULT_DIR]
Writes to RESULT_DIR:
  validation_summary.csv     per (check, dataset, model): the stored reference vs an independent computation
      core    d <= 12: closed form (LR) / interventional TreeSHAP (RF, XGB) vs full enumeration, all prepared instances (protocol-F background)
      enum20  d = 20: stored reference vs full enumeration of 2^20 coalitions, first N instances
      conv    MLP 'converged_perm' reference vs an independent re-run (different seeds), all instances
  validation_estimators.csv  protocol F cells with an exact reference: the error of the library explainers against it, per budget
                             (read from cell_summary.csv; needs analyze_grid.py first)"""
import sys, os, glob; sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent / "src"))
import numpy as np, pandas as pd
import analysis as A

out = sys.argv[1] if len(sys.argv) > 1 else A.OUT
resdir = sys.argv[2] if len(sys.argv) > 2 else str(__import__("pathlib").Path(__file__).resolve().parent.parent / "results")
os.makedirs(resdir, exist_ok=True)
rows = []
for f in sorted(glob.glob(os.path.join(out, "validation", "*.npz"))):
    mode, rest = os.path.basename(f)[:-4].split("_", 1)
    dn, mn = rest.rsplit("_", 1)
    z = np.load(f); a, b = z["a"], z["b"]
    rec = A.load_setup(dn, mn, out)
    nrm = np.linalg.norm(b, axis=1)
    rows.append(dict(check=mode, dataset=dn, model=mn, d=a.shape[1], n_inst=a.shape[0], stored_ref_kind=rec["kindF"],
                     max_abs_diff=float(np.abs(a - b).max()), median_rel_l2=float(np.median(z["rel_l2"])), max_rel_l2=float(z["rel_l2"].max()),
                     min_cap3=float(z["cap3"].min()), share_cap3_ge_095=float((z["cap3"] >= 0.95 - 1e-12).mean()),
                     max_sign_err=float(z["sign_err"].max()), max_abs_diff_over_norm=float((np.abs(a - b).max(1) / np.maximum(nrm, 1e-300)).max()),
                     note={"core": "closed form / TreeSHAP vs full enumeration", "enum20": "stored reference vs full 2^20 enumeration",
                           "conv": "converged reference vs independent re-run (agreement of two estimates, not error of the reference)"}[mode]))
pd.DataFrame(rows).to_csv(os.path.join(resdir, "validation_summary.csv"), index=False)
cs_path = os.path.join(resdir, "cell_summary.csv")
if os.path.exists(cs_path):
    cs = pd.read_csv(cs_path)
    ex = cs[(cs.protocol == "F") & cs.ref_kind.astype(str).str.startswith("exact")]
    keep = ["dataset", "model", "explainer", "m", "rows_B", "is_default", "exact_by_construction", "d", "ref_kind", "n_inst", "R",
            "rel_l2", "cap3", "sign_err", "frac_adequate", "ci_lo", "ci_hi", "verdict", "complete"]
    ex[keep].to_csv(os.path.join(resdir, "validation_estimators.csv"), index=False)
print("validation summary:", len(rows), "checks")
