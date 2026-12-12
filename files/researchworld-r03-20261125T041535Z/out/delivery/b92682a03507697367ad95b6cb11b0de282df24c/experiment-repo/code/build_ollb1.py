"""Parse Open LLM Leaderboard v1 archive (pinned) into model x 62 benchmark matrices.
Metric per benchmark (Open LLM Leaderboard v1 convention): arc:challenge acc_norm, hellaswag acc_norm,
hendrycksTest-* acc, truthfulqa:mc mc2, winogrande acc, gsm8k acc. Keeps the latest file per model name.
Outputs: score matrix, stderr matrix, n-questions row, per-model meta (timestamp, name, org)."""
import json, os, sys, re, glob
import numpy as np, pandas as pd
from multiprocessing import Pool
ROOT, OUT = sys.argv[1], sys.argv[2]

def metric_of(b):
    if 'arc:challenge' in b or 'hellaswag' in b: return 'acc_norm'
    if 'truthfulqa' in b: return 'mc2'
    return 'acc'

def parse(f):
    try: d = json.load(open(f))
    except Exception: return None
    r = {k.split('|')[1]: v for k, v in d['results'].items() if k.startswith('harness|') and 'all' != k}
    st = {k.split('|')[1]: v for k, v in d.get('summary_tasks', {}).items()}
    sc, se, nq = {}, {}, {}
    for b, v in r.items():
        m = metric_of(b)
        if m in v:
            sc[b] = v[m]; se[b] = v.get(m + '_stderr', np.nan)
            s = st.get(b)
            nq[b] = (s.get('truncated', 0) + s['non_truncated']) if (s and 'non_truncated' in s) else np.nan
    mt = re.search(r'results_(\d{4}-\d\d-\d\dT\d\d-\d\d-\d\d)', f)
    ts = mt.group(1) if mt else '0000-00-00T00-00-00'  # one file (facebook/opt-30b) has no timestamp
    name = d['config_general'].get('model_name') or os.path.dirname(os.path.relpath(f, ROOT))
    return dict(file=os.path.relpath(f, ROOT), name=os.path.dirname(os.path.relpath(f, ROOT)), ts=ts, sc=sc, se=se, nq=nq,
                dtype=d['config_general'].get('model_dtype'), size=d['config_general'].get('model_size'))

if __name__ == '__main__':
    files = sorted(glob.glob(f'{ROOT}/**/results_*.json', recursive=True))
    with Pool(2) as p: recs = [r for r in p.map(parse, files, chunksize=50) if r]
    n_all = len(recs)
    by = {}
    for r in recs:  # latest file per model (directory name)
        key = (len(r['sc']) >= 60, r['ts'])  # prefer the latest file that is (near-)complete
        if r['name'] not in by or key > (len(by[r['name']]['sc']) >= 60, by[r['name']]['ts']): by[r['name']] = r
    recs = [by[k] for k in sorted(by)]
    S = pd.DataFrame({r['name']: r['sc'] for r in recs}).T
    E = pd.DataFrame({r['name']: r['se'] for r in recs}).T.reindex_like(S)
    NQ = pd.DataFrame({r['name']: r['nq'] for r in recs}).T.reindex_like(S)
    meta = pd.DataFrame([{k: r[k] for k in ('name', 'ts', 'file', 'dtype', 'size')} for r in recs]).set_index('name')
    meta['n_obs'] = S.notna().sum(axis=1)
    os.makedirs(OUT, exist_ok=True)
    S.to_parquet(f'{OUT}/ollb1_score.parquet'); E.to_parquet(f'{OUT}/ollb1_stderr.parquet')
    NQ.median().to_frame('nq').to_parquet(f'{OUT}/ollb1_nq.parquet'); meta.to_parquet(f'{OUT}/ollb1_meta.parquet')
    print('files', n_all, 'models', len(recs), S.shape)
    print(meta.n_obs.value_counts().head(8))
