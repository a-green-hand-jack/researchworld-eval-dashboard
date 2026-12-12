"""Build the OLL-v1 (62 tasks) matrix: all models with the 62 tasks; drop exact duplicate score vectors (re-submissions).
Usage: python scripts/03_build_oll.py RAW.parquet OUT_DIR"""
import sys, os, json
import pandas as pd
raw, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
d = pd.read_parquet(raw)
n0 = len(d)
tasks = [c for c in d.columns if c not in ('model', 'date', 'model_sha', 'model_size', 'model_dtype', 'eval_time')]
d = d.dropna(subset=tasks)
d = d.drop_duplicates(subset=tasks)
d['org'] = d.model.str.split('/').str[0]
log = dict(models_raw=n0, models=len(d), tasks=len(tasks), orgs=int(d.org.nunique()), date_min=d.date.min(), date_max=d.date.max())
d.drop(columns='org').to_parquet(os.path.join(out, 'oll_old_score.parquet'))
json.dump(log, open(os.path.join(out, 'oll_build_log.json'), 'w'), indent=1); print(log)
