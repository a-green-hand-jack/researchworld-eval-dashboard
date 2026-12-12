"""Copy of an OLB data directory (olb_matrix.py output) whose models.csv has org := uploader (the part of the model name before '/'), the family stem kept as org_family_stem; the matrix and task files are linked.
usage: python olb_uploader_dir.py <olb_data_dir> <out_dir>   (then code/44_olb_uploader.sh <out_dir> <work_dir> <results_dir>)"""
import os, sys, pandas as pd
src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
m = pd.read_csv(os.path.join(src, "models.csv")); m["org_family_stem"] = m["org"]; m["org"] = m["uploader"]; m.to_csv(os.path.join(out, "models.csv"), index=False)
for f in ("matrix_long.parquet", "tasks.csv"):
    p = os.path.join(out, f)
    if not os.path.lexists(p): os.symlink(os.path.abspath(os.path.join(src, f)), p)
print(m.org.nunique(), "uploader groups,", len(m), "models")
