"""Pass 1: from raw run outputs to instance-level metric tables.
Outputs (results/tables/): inst_metrics.csv.gz (one row per dataset, model, explainer, budget, instance[, seed]),
halves.csv.gz (H6 split-half pairs), ref_validation.csv (pe64 reference vs exact TreeSHAP on rf), noise_inst.csv.gz (H5).
python -I /work/code/analyze_inst.py"""
import os, sys, glob, time
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd
from analysis_lib import *
import run_main as rm

RES = "/work/results"; TAB = f"{RES}/tables"; os.makedirs(TAB, exist_ok=True)

def load_ref(ds, mk, seed, inst):
    z = np.load(f"{RES}/ref/{ds}_{mk}_s{seed}_i{inst}.npz")
    return z["phi"], str(z["method"]), z

def main_rows():
    rows, halves = [], []
    for ds in rm.DATASETS:
        for mk in rm.MODELS:
            for inst in range(rm.n_inst_of(ds)):
                f = f"{RES}/main/{ds}_{mk}_s0_i{inst}.npz"
                if not os.path.exists(f): continue
                z = np.load(f); ref, meth, _ = load_ref(ds, mk, 0, inst); d = len(ref)
                for key in sorted({k[:-4] for k in z.files if k.endswith("|phi")}):
                    e, m, = key.split("|"); phi = z[key + "|phi"]; R = len(phi)
                    pm = pairwise_metrics(phi); rf = ref_metrics(phi, ref)
                    row = dict(dataset=ds, model=mk, d=d, explainer=e, mult=float(m), inst=inst, ref_method=meth,
                               rows=z[key + "|rows"].mean(), cpu=z[key + "|cpu"].mean(), nonzero=float((phi != 0).sum(1).mean()))
                    row.update({f"pair_{k}": v for k, v in pm.items()})
                    row.update({f"ref_{k}": v for k, v in rf.items()})
                    rows.append(row)
                    if e in ("ke_noreg", "pe"):
                        T3r = set(tops(ref[None, :])[0][:3])
                        for r in range(0, R - 1, 2):
                            a, b = phi[r], phi[r + 1]; c = (a + b) / 2
                            Ta, Tb, Tc = tops(a[None])[0], tops(b[None])[0], tops(c[None])[0]
                            ac = np.sort(np.abs(c))[::-1]
                            halves.append(dict(dataset=ds, model=mk, explainer=e, mult=float(m), inst=inst, pair=r // 2, ref_method=meth,
                                               half_ov3=len(set(Ta[:3]) & set(Tb[:3])) / 3, half_eq3=float(set(Ta[:3]) == set(Tb[:3])),
                                               comb_eq3_ref=float(set(Tc[:3]) == T3r), comb_ov3_ref=len(set(Tc[:3]) & T3r) / 3,
                                               gap=(ac[2] - ac[3]) / (ac[2] + 1e-12) if d > 3 else np.nan,
                                               single_eq3_ref=float(set(Ta[:3]) == T3r)))
    return pd.DataFrame(rows), pd.DataFrame(halves)

def ref_validation():
    rows = []
    for ds in ("german", "arrhythmia"):
        for inst in range(20):
            f = f"{RES}/ref/{ds}_rf_s0_i{inst}.npz"
            if not os.path.exists(f): continue
            z = np.load(f)
            if "phi_pe64" not in z.files: continue
            ex, pe = z["phi"], z["phi_pe64"]
            r = ref_metrics(pe[None, :], ex)
            rows.append(dict(dataset=ds, inst=inst, **{f"pe64_vs_exact_{k}": v for k, v in r.items()}))
    return pd.DataFrame(rows)

def noise_rows():
    rows = []
    for ds in rm.DATASETS:
        for mk in ("rf", "xgb"):
            f = f"{RES}/noise/{ds}_{mk}.npz"
            if not os.path.exists(f): continue
            z = np.load(f)
            for src in ("bg", "rt"):
                A = z[f"phi_{src}"]                                 # (J, N, d)
                for i in range(A.shape[1]):
                    pm = pairwise_metrics(A[:, i, :])
                    rows.append(dict(dataset=ds, model=mk, source=src, inst=i, **{f"pair_{k}": v for k, v in pm.items()}))
    return pd.DataFrame(rows)

if __name__ == "__main__":
    t0 = time.time()
    inst, halves = main_rows()
    inst.to_csv(f"{TAB}/inst_metrics.csv.gz", index=False); halves.to_csv(f"{TAB}/halves.csv.gz", index=False)
    print("inst rows", len(inst), "halves rows", len(halves), round(time.time() - t0), "s")
    rv = ref_validation(); rv.to_csv(f"{TAB}/ref_validation.csv", index=False); print("refval rows", len(rv))
    nz = noise_rows(); nz.to_csv(f"{TAB}/noise_inst.csv.gz", index=False); print("noise rows", len(nz))
