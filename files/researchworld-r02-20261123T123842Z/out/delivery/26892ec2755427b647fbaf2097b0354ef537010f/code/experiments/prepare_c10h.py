"""Build per-image annotator counts from the raw CIFAR-10H csv; check against the released counts."""
import sys, zipfile, io
import numpy as np, pandas as pd
d = sys.argv[1]
z = zipfile.ZipFile(f"{d}/cifar10h-raw.zip")
name = [n for n in z.namelist() if n.endswith(".csv")][0]
df = pd.read_csv(z.open(name))
df = df[df.is_attn_check == 0]
df = df[df.cifar10_test_test_idx >= 0]
counts = np.zeros((10000, 10), int)
np.add.at(counts, (df.cifar10_test_test_idx.values, df.chosen_label.values), 1)
rel = np.load(f"{d}/cifar10h-counts.npy")
print("raw rows", len(df), "annotators", df.annotator_id.nunique(), "match released counts:", (counts == rel).all(),
      "max abs diff", np.abs(counts - rel).max())
M = counts.sum(1)
print("annotators per image: min %d median %d max %d" % (M.min(), np.median(M), M.max()))
np.savez(f"{d}/c10h_counts.npz", counts=counts, rel=rel)
