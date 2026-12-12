"""Regression check between the first synthetic run and the rerun after the AKM tie fix.
usage: compare_runs.py OLD.parquet NEW.parquet
Same cells, same seeds: every column except the AKM protocol rows (and their derived columns) must be identical (bit-for-bit up to float32 storage);
the rows of protocols akm_cond/akm_hybrid may differ.  Fails loudly otherwise.  Prints how the AKM rows moved."""
import sys, numpy as np, pandas as pd
o, n = pd.read_parquet(sys.argv[1]), pd.read_parquet(sys.argv[2])
key = [c for c in o.columns if c.startswith("pool_")] + ["proc", "n", "K", "protocol", "rep", "alpha"]
extra = set(o.columns) ^ set(n.columns)   # columns added/removed between code versions (reported; the common columns are compared)
assert extra <= {"deployed_cfg", "Keff_ic", "se_idio_sel", "pred_keff_ic", "pred_keff_ic_idio"}, extra
o, n = o[[c for c in o.columns if c in n.columns]], n[[c for c in n.columns if c in o.columns]]
assert len(o) == len(n) and not o.duplicated(key).any() and not n.duplicated(key).any()
m = o.merge(n, on=key, suffixes=("_o", "_n"), validate="1:1"); assert len(m) == len(o), "cell keys differ"
akm = m.protocol.isin(["akm_cond", "akm_hybrid"]); res = {}
for c in o.columns:
    if c in key: continue
    if not pd.api.types.is_numeric_dtype(o[c]):
        res[c] = int((m[c + "_o"] != m[c + "_n"]).sum()); continue
    a, b = m[c + "_o"].astype(float), m[c + "_n"].astype(float)
    same = (a == b) | (a.isna() & b.isna()) | ((a - b).abs() <= 1e-6 * (1 + a.abs()))
    if akm.any() and c in ("point", "lo2", "hi2", "lo1", "err", "cover2", "cover1", "width2"): same = same | akm
    res[c] = int((~same).sum())
bad = {c: k for c, k in res.items() if k}
assert not bad, f"non-AKM values changed: {bad}"
d = m[akm]
print(f"{sys.argv[2]} (columns not compared: {sorted(extra)}): {len(m)} rows identical outside the AKM rows ({int(akm.sum())} AKM rows); AKM cover2 old {d.cover2_o.mean():.4f} -> new {d.cover2_n.mean():.4f}; cover1 {d.cover1_o.mean():.4f} -> {d.cover1_n.mean():.4f}")
