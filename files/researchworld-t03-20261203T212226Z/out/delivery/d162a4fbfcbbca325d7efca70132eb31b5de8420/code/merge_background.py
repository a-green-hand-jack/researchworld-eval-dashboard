"""usage: python merge_background.py DATASET MODEL  -- joins the parts written by `stage_background.py DS MODEL K0 K1`
into results/background/DATASET_MODEL.npz (all K = 20 draws required)."""
import glob, sys
import numpy as np
from study import *
ds, kind = sys.argv[1], sys.argv[2]
parts = sorted(glob.glob(f"{WORK}/background_parts/{ds}_{kind}_*.npz"), key=lambda f: int(f.rsplit("_", 1)[1][:-4]))
z = [np.load(f) for f in parts]
phi = np.concatenate([p["phi"] for p in z])
assert phi.shape[0] == 20, phi.shape
np.savez_compressed(f"{RESULTS}/background/{ds}_{kind}.npz", phi=phi, inst=z[0]["inst"])
print(phi.shape)
