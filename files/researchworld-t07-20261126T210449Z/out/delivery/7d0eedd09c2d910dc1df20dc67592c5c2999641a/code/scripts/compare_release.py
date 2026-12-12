"""Compare the result files of two runs of the analysis:  python3 compare_release.py REF_RELEASE_DIR NEW_RELEASE_DIR
For every CSV (lines starting with # are headers) present in both directories: rows are matched by position (the analysis writes them in a fixed order),
non-numeric cells must be equal (a difference there, e.g. a changed verdict, is counted), numeric cells are compared by max absolute difference and by the
max relative difference over cells whose reference value is not below 1e-6 in absolute value."""
import sys, os, glob
import numpy as np
import pandas as pd

A, B = sys.argv[1:3]
print(f"{'file':44s} {'rows':>7s} {'text-cells-changed':>19s} {'max|diff|':>10s} {'max rel diff':>13s}")
for f in sorted(glob.glob(os.path.join(A, "*.csv"))):
    name = os.path.basename(f)
    g = os.path.join(B, name)
    if not os.path.exists(g):
        print(f"{name:44s} missing in {B}"); continue
    a = pd.read_csv(f, comment="#"); b = pd.read_csv(g, comment="#")
    if a.shape != b.shape or list(a.columns) != list(b.columns):
        print(f"{name:44s} shape {a.shape} vs {b.shape}"); continue
    num = [c for c in a.columns if pd.api.types.is_numeric_dtype(a[c]) and pd.api.types.is_numeric_dtype(b[c])]
    txt = [c for c in a.columns if c not in num]
    chg = int(sum((a[c].fillna("") != b[c].fillna("")).sum() for c in txt))
    x, y = a[num].to_numpy(float), b[num].to_numpy(float)
    ok = ~(np.isnan(x) & np.isnan(y))
    d = np.where(ok, np.abs(x - y), 0.0)
    r = np.where(ok & (np.abs(x) >= 1e-6), d / np.maximum(np.abs(x), 1e-300), 0.0)
    print(f"{name:44s} {len(a):7d} {chg:19d} {np.nanmax(d) if d.size else 0:10.3g} {np.nanmax(r) if r.size else 0:13.3g}")
