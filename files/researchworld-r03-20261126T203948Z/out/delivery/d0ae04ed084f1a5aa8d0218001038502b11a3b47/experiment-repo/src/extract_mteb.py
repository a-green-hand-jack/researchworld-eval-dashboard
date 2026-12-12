"""Extract the model x task main-score table from the pinned MTEB results checkout.

usage: python extract_mteb.py <results_dir> <out_dir>
Writes mteb_long.parquet (one row per model, task: split-and-subset-averaged main score in points),
mteb_models.parquet (model metadata incl. release_date, n_parameters), mteb_tasks.parquet (task metadata).
Cell rule: eval split = first of the task's declared eval_splits found in the file; score = mean of
main_score over hf_subsets of that split (n_subsets stored so that downstream code can drop cells
whose subset count differs from the task's modal count). If a model has several revision folders, the
revision with the most task files is read first and others only fill tasks it lacks.
"""
import json, sys, os
from multiprocessing import Pool
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)

def task_meta():
    import mteb
    rows = []
    for t in mteb.get_tasks(exclude_superseded=False):
        m = t.metadata
        rows.append(dict(task=m.name, type=m.type, main_score=m.main_score,
                         eval_splits=list(m.eval_splits), modalities=list(getattr(m, 'modalities', []) or []),
                         n_langs=len(m.languages), domains=list(m.domains or [])))
    return pd.DataFrame(rows)

def read_model(mdir):
    base = os.path.join(root, mdir)
    revs = [r for r in os.listdir(base) if os.path.isdir(os.path.join(base, r))]
    files = {r: [f for f in os.listdir(os.path.join(base, r)) if f.endswith('.json') and f != 'model_meta.json'] for r in revs}
    revs.sort(key=lambda r: -len(files[r]))
    cells, meta = {}, {}
    for r in revs:
        mp = os.path.join(base, r, 'model_meta.json')
        if os.path.exists(mp) and not meta:
            try: meta = json.load(open(mp)); meta['revision_dir'] = r
            except Exception: pass
        for f in files[r]:
            task = f[:-5]
            if task in cells: continue
            try: d = json.load(open(os.path.join(base, r, f)))
            except Exception: continue
            sc = d.get('scores', {})
            cells[task] = dict(scores=sc, rev=r, ver=d.get('mteb_version'), task_name=d.get('task_name', task))
    rows = []
    for task, c in cells.items():
        rows.append((mdir, c['task_name'], c['rev'], c['ver'], json.dumps({s: [e.get('main_score') for e in v] for s, v in c['scores'].items()})))
    return mdir, meta, rows, {r: len(files[r]) for r in revs}

if __name__ == '__main__':
    models = sorted(m for m in os.listdir(root) if os.path.isdir(os.path.join(root, m)))
    with Pool(2) as p:
        res = p.map(read_model, models, chunksize=8)
    tm = task_meta()
    splits = {r.task: r.eval_splits for r in tm.itertuples()}
    long, mrows = [], []
    for mdir, meta, rows, nrev in res:
        mrows.append(dict(model=mdir, name=meta.get('name'), release_date=meta.get('release_date'),
                          n_parameters=meta.get('n_parameters'), embed_dim=meta.get('embed_dim'),
                          max_tokens=meta.get('max_tokens'), license=meta.get('license'),
                          open_weights=meta.get('open_weights'), n_revisions=len(nrev), n_files=max(nrev.values()) if nrev else 0))
        for model, task, rev, ver, sj in rows:
            sc = json.loads(sj)
            sp = None
            for s in splits.get(task, ['test']):
                if s in sc and sc[s]: sp = s; break
            if sp is None:
                for s in ('test', 'validation', 'dev', 'train'):
                    if s in sc and sc[s]: sp = s; break
            if sp is None: continue
            v = [x for x in sc[sp] if x is not None]
            if not v: continue
            long.append((model, task, sp, 100 * sum(v) / len(v), len(v), rev, ver))
    L = pd.DataFrame(long, columns=['model', 'task', 'split', 'score', 'n_subsets', 'revision', 'mteb_version'])
    L.to_parquet(os.path.join(out, 'mteb_long.parquet'))
    pd.DataFrame(mrows).to_parquet(os.path.join(out, 'mteb_models.parquet'))
    tm['eval_splits'] = tm.eval_splits.map(list); tm.to_parquet(os.path.join(out, 'mteb_tasks.parquet'))
    print(L.shape, L.model.nunique(), L.task.nunique())
