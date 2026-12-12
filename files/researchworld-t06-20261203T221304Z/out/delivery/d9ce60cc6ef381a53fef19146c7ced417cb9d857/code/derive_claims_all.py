"""One flat table of every claim x family x unit row with the derived columns of analysis_load.load() (se_model, Neff_model, rho_*, kappa_m, kappa_s, tau, tau_touch, tau_ij, ...)
and the flags of hyp.select: tested (vote unit, z_vote >= 2, family remove / flip_pooled), censored (no verified reversal within kmax = N/3), trivial (k_best < 5).
usage: derive_claims_all.py -> results/derived/claims_all.parquet (disconnected-graph claims already dropped by load())"""
import os
import analysis_load as L
d = L.load()
d["tested"] = (d.unit == "vote") & (d.z_vote >= 2) & d.family.isin(["remove", "flip_pooled"])
d["censored"] = d.k_best.isna(); d["trivial"] = d.k_best < 5
for c in d.columns:
    if d[c].dtype == object: d[c] = d[c].astype(str)
os.makedirs("/hutian/repo/results/derived", exist_ok=True)
d.to_parquet("/hutian/repo/results/derived/claims_all.parquet", compression="zstd", index=False)
print(d.shape, d.tested.sum())
