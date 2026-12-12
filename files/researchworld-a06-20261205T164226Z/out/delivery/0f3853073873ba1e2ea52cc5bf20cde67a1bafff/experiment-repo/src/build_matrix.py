"""Assemble the response matrix from the shard files.  usage: build_matrix.py 'OUTDIR/full_*.npz' configs_full.json OUT.npz
R[config, item] = 1 if the config's argmax option letter is the correct answer; items are in data/item_order positions (seed 20260101), U = positions [0,5000), T = [5000,8000).
OUT.npz: R (uint8), names, pool, prefix, qid, category.  Raw letter-logit scores stay in the shard files (not delivered; 176x8000x10 floats)."""
import sys, numpy as np
from real_data import load_matrix
R, S, cfg, qid, cat = load_matrix(sys.argv[1], sys.argv[2])
assert R.shape[0] == len(cfg), (R.shape, len(cfg))
np.savez_compressed(sys.argv[3], R=R.astype(np.uint8), names=np.array([c["name"] for c in cfg]), pool=np.array([c["pool"] for c in cfg]),
                    prefix=np.array([c["prefix"] for c in cfg]), qid=qid, category=cat.astype(str))
print("matrix", R.shape, "mean acc", R.mean())
