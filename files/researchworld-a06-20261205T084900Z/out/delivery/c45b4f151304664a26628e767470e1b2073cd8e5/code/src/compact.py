"""Compact the raw per-case run files (float32, categorical protocol names, zstd) for delivery under results/cases/.
Usage: compact.py OUTDIR STEM [STEM ...]   (stem = path without _cells/_reps/_protocols.parquet). Lossless up to float32 (~1e-7 relative)."""
import sys, os, pandas as pd
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for s in sys.argv[2:]:
    b = os.path.basename(s)
    pd.read_parquet(s + "_cells.parquet").to_parquet(f"{out}/{b}_cells.parquet", compression="zstd")
    r = pd.read_parquet(s + "_reps.parquet")
    for c in r.columns:
        if r[c].dtype == "float64": r[c] = r[c].astype("float32")
    r.to_parquet(f"{out}/{b}_reps.parquet", compression="zstd", compression_level=19)
    if os.path.exists(s + "_protocols.parquet"):
        p = pd.read_parquet(s + "_protocols.parquet")
        for c in ["est", "lo", "hi", "target"]: p[c] = p[c].astype("float32")
        for c, t in [("cell_id", "int16"), ("rep", "int32"), ("delivered", "int16"), ("boot", "int16")]:
            if c in p: p[c] = p[c].astype(t)
        for c in ["protocol", "kind"]:
            if c in p: p[c] = p[c].astype("category")
        p.to_parquet(f"{out}/{b}_protocols.parquet", compression="zstd", compression_level=19)
