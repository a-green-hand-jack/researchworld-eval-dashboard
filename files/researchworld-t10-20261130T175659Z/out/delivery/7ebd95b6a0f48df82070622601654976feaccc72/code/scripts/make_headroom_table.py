"""Reshape results/e1_screen.csv into the long `headroom_screen.csv` (population ceiling, Table 1 / Fig. 1b).
One row per dataset x information set x calibrator x N/n in {1, 10, inf}. Width ratio = sqrt(V_eff / V_PPI++) (<=1; 1 = no headroom)."""
import os, sys, numpy as np, pandas as pd
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, ".."))
from pwci.data import DATASETS

e0 = pd.read_csv(os.path.join(here, "..", "results", "e0_audit.csv"))
Y_TYPE = {r.dataset: ("binary" if r.Y_type == "binary" else "score") for r in e0.itertuples()}
s = pd.read_csv(os.path.join(here, "..", "results", "e1_screen.csv"))
COLS = {1: "ratio_n100_N100", 10: "ratio_n100_N1000", np.inf: "ratio_inf"}
rows = []
for _, r in s.iterrows():
    for r_over, col in COLS.items():
        w, wlo, whi = r[col], r[col + "_lo"], r[col + "_hi"]
        info = "f+X" if r["info"] == "f+X" else "f"
        rows.append(dict(
            dataset=r["dataset"], estimand="mean", info_set=info, calibrator=r["calibrator"], y_type=Y_TYPE[r["dataset"]],
            n_pool=int(r["M"]), N_over_n=r_over, EVarY_given_S=r["mse_cal"], VarY=r["var_Y"],
            Dhat=r["D"], Dhat_lo=r["D_rel_lo"] * r["mse_cal"], Dhat_hi=r["D_rel_hi"] * r["mse_cal"],
            ratio_D_over_EVar=r["D_rel"], ratio_D_over_EVar_lo=r["D_rel_lo"], ratio_D_over_EVar_hi=r["D_rel_hi"],
            Veff_over_Vppipp=w ** 2, Veff_over_Vppipp_lo=wlo ** 2, Veff_over_Vppipp_hi=whi ** 2,
            width_ratio_ceiling=w, width_ratio_ceiling_lo=wlo, width_ratio_ceiling_hi=whi,
            frac_var_explained_linear=r["frac_var_explained_lin"], frac_var_explained_calibrated=r["frac_var_explained_cal"],
            computed_on=("whole pool as population; 10-fold out-of-fold losses; linear fit vs " + r["calibrator"] +
                         "; D = CV-MSE(linear) - CV-MSE(calibrator), clipped at 0 for ratios; bootstrap (300) over pool rows, "
                         "OOF predictions held fixed; 95% percentile CI; seed 20261201")))
out = pd.DataFrame(rows)
out.to_csv(os.path.join(here, "..", "results", "headroom_screen.csv"), index=False)
print(out[out.N_over_n == np.inf][["dataset", "info_set", "calibrator", "ratio_D_over_EVar", "width_ratio_ceiling", "width_ratio_ceiling_lo", "width_ratio_ceiling_hi"]].round(4).to_string())
