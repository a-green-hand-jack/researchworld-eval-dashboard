"""Pack the raw p3_adapt.py runs for delivery (lossless up to float32): results/cases/p3_adapt_reps.parquet (one row per world and checkpoint, proc chain or rs: K, reported, fresh,
delta) and p3_adapt_protocols.parquet (chain rows: est, hw = half-width of the symmetric interval, so lo = est - hw, hi = est + hw; target only where it differs from `fresh`, i.e. for R2,
whose target is the fresh accuracy of ITS delivered config; else NaN and the target is `fresh`). p3_summary.py unpacks them.
Usage: p3_pack.py OUTDIR RAW.parquet [RAW.parquet ...]"""
import sys, os, numpy as np, pandas as pd
out = sys.argv[1]; d = pd.concat([pd.read_parquet(f) for f in sys.argv[2:]], ignore_index=True)
keys = ["n", "phi", "rho", "psi", "rep", "rounds", "proc"]
r = d[d.protocol == "R0"][keys + ["K", "reported", "fresh", "delta"]].copy()
p = d[d.proc == "chain"].copy()
p["hw"] = ((p.hi - p.lo) / 2).astype("float32"); p["target"] = np.where(p.protocol == "R2", p.target, np.nan).astype("float32")
p = p[keys + ["protocol", "est", "hw", "target"]]
for t in (r, p):
    for c in ["phi", "rho", "psi"]: t[c] = t[c].astype("float32")
    for c in ["n", "rounds", "rep"]: t[c] = t[c].astype("int16")
    if "K" in t: t["K"] = t["K"].astype("int16")
p["protocol"] = p.protocol.astype("category"); r["proc"] = r.proc.astype("category"); p["proc"] = p.proc.astype("category")
r.to_parquet(f"{out}/p3_adapt_reps.parquet", compression="zstd", compression_level=19); p.to_parquet(f"{out}/p3_adapt_protocols.parquet", compression="zstd", compression_level=19)
print("packed", len(r), len(p))
