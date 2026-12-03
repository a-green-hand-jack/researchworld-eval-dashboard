"""Number of evaluation items per (model, subject) of the HELM MMLU v1.13.0 tables (the '# eval' column).
   python code/helm_neval.py <raw_dir> <out.csv>"""
import sys, json, pathlib, pandas as pd
raw = pathlib.Path(sys.argv[1]); cols = {}
for fn in sorted(raw.glob("mmlu_mmlu_subject_*.json")):
    d = json.loads(fn.read_bytes()); hdr = [h["value"] for h in d["header"]]; j = hdr.index("# eval")
    cols[d["name"].split(":", 1)[1]] = {r[0]["value"]: r[j].get("value") for r in d["rows"]}
df = pd.DataFrame(cols); df.index.name = "model"; df.to_csv(sys.argv[2]); print(df.shape, df.min().min(), df.max().max())
