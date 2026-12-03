"""Parse pinned MTEB results into model x task matrices (main score per task).
Primary rule (A): task value = mean of main_score over all (split, hf_subset) entries.
Sensitivity rule (B): mean over entries of the 'test' split only (falls back to the only split if no test).
Per model: the revision directory with most task files is used (deterministic tie-break: name)."""
import json, os, sys, glob
import numpy as np, pandas as pd
from multiprocessing import Pool
ROOT = sys.argv[1]; OUT = sys.argv[2]

def parse_model(m):
    d = os.path.join(ROOT, m)
    revs = [r for r in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, r))]
    if not revs: return m, None, {}, {}, {}
    best = max(revs, key=lambda r: (len([f for f in os.listdir(os.path.join(d, r)) if f != 'model_meta.json']), r))
    rd = os.path.join(d, best)
    A, B = {}, {}
    meta = {}
    mp = os.path.join(rd, 'model_meta.json')
    if os.path.exists(mp):
        try: meta = json.load(open(mp))
        except Exception: meta = {}
    for f in os.listdir(rd):
        if f == 'model_meta.json' or not f.endswith('.json'): continue
        try: j = json.load(open(os.path.join(rd, f)))
        except Exception: continue
        sc = j.get('scores', {})
        allv, testv = [], []
        for split, ents in sc.items():
            for e in ents:
                v = e.get('main_score')
                if v is None or not np.isfinite(v): continue
                allv.append(v)
                if split == 'test': testv.append(v)
        if not allv: continue
        t = j.get('task_name', f[:-5])
        A[t] = float(np.mean(allv))
        B[t] = float(np.mean(testv)) if testv else float(np.mean(allv))
    tr = meta.get('training_datasets')
    return m, best, A, B, dict(release_date=meta.get('release_date'), n_parameters=meta.get('n_parameters'),
        training_datasets=sorted(tr.keys()) if isinstance(tr, dict) else (tr if tr else None), name=meta.get('name'),
        adapted_from=meta.get('adapted_from'), n_tasks=len(A), revision=best)

if __name__ == '__main__':
    models = sorted(m for m in os.listdir(ROOT) if os.path.isdir(os.path.join(ROOT, m)))
    with Pool(2) as p: res = p.map(parse_model, models, chunksize=8)
    A = pd.DataFrame({m: a for m, r, a, b, meta in res if a}).T.sort_index()
    B = pd.DataFrame({m: b for m, r, a, b, meta in res if b}).T.sort_index()
    meta = pd.DataFrame({m: meta for m, r, a, b, meta in res if a}).T
    meta['training_datasets'] = meta['training_datasets'].apply(lambda x: json.dumps(x) if x is not None else None)
    os.makedirs(OUT, exist_ok=True)
    A.to_parquet(f'{OUT}/mteb_A.parquet'); B.to_parquet(f'{OUT}/mteb_B.parquet'); meta.to_parquet(f'{OUT}/mteb_meta.parquet')
    print(A.shape, B.shape, A.notna().sum().describe())
