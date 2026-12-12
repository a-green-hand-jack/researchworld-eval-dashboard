"""Assemble run/bgstudy.py parts (bgstudy_parts/<dataset>_<model>_K<K>_<j0>-<j1>.npz) into bgstudy/<dataset>_<model>.npz (phi (4, 20, n, d))."""
import sys, glob, os
import numpy as np
dn, mn = sys.argv[1:3]; out = os.environ.get("SHAPREL_OUT", "/hutian/out")
Ks = [10, 50, 100, 500]; fs = sorted(glob.glob(os.path.join(out, "bgstudy_parts", f"{dn}_{mn}_K*_*-*.npz")))
parts = [np.load(f) for f in fs]; n, d = parts[0]["phi"].shape[1:]
phi = np.full((4, 20, n, d), np.nan)
for p in parts: phi[Ks.index(int(p["K"])), int(p["j0"]):int(p["j1"])] = p["phi"]
assert np.isfinite(phi).all(), "missing draws"
np.savez_compressed(os.path.join(out, "bgstudy", f"{dn}_{mn}.npz"), phi=phi, Ks=np.array(Ks), kind=parts[0]["kind"])
print("merged", len(parts), "parts", phi.shape)
