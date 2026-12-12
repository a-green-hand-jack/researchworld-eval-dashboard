"""Per-case export of the fine-grid top-1 outcomes behind the exact uniform comparator of the escalation analysis (scripts/fine_grid.py).
usage: export_fine.py -> results/fine_grid_top1.npz. Keys '<dataset>_<model>__<estimator>': bit-packed uint8 along the last axis of an array (100 instances, 100 repeats, 43 budgets);
unpack with np.unpackbits(a, axis=-1, count=43). 'budgets_<d>' holds the nominal evaluation budgets of the 43 fine points for dimension d, 'j' the log2 multiples of the library default (2d+2048)."""
import os, glob
import numpy as np

WORK = os.environ.get("SHAPSTAB_WORK", "/hutian/work")
OUT = os.path.join(os.path.dirname(__file__), "..", "results", "fine_grid_top1.npz")
out = {}
for f in sorted(glob.glob(f"{WORK}/fine/*.npz")):
    z = np.load(f); cell = os.path.basename(f)[:-4]
    for e in ("ks", "ks_cl", "perm"):
        out[f"{cell}__{e}"] = np.packbits(z[f"top1__{e}"].astype(np.uint8), axis=-1)
    out[f"budgets_d{int(z['d'])}"] = z["budgets"]; out["j"] = z["j"]
np.savez_compressed(OUT, **out)
print(len(out), "arrays", os.path.getsize(OUT) / 1e6, "MB")
