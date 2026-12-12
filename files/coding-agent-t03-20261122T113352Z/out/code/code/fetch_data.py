"""Download public datasets into /work/data (argv[1]=data dir). Run: python code/fetch_data.py data"""
import sys, os, hashlib
import pandas as pd
from sklearn.datasets import fetch_openml
out = sys.argv[1]
os.makedirs(out, exist_ok=True)
for name, did in [("pima", 37), ("gmsc", 46929)]:
    d = fetch_openml(data_id=did, as_frame=True, parser="auto", data_home=os.path.join(out, "openml_cache"))
    df = d.frame
    df.to_csv(os.path.join(out, f"{name}.csv"), index=False)
    print(name, df.shape, d.details.get("version"), d.details.get("upload_date"), list(df.columns))
