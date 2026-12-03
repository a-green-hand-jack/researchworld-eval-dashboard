"""One-pass extraction of the pinned MTEB results checkout into compact tables.

Usage: python scripts/01_extract_mteb.py <path to results/ dir> <out dir>
Outputs (out dir): mteb_long.parquet  one row per (model_dir, revision, task, split, hf_subset)
                   mteb_models.parquet model_meta.json fields per (model_dir, revision)
                   mteb_tasks.parquet task metadata from the mteb package (type, languages, domains)
No score is aggregated here; aggregation over splits/subsets is done in 02_build_matrices.py.
"""
import os, sys, json
import numpy as np
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
def do_model(m):
    rows, metas, skipped = [], [], []
    mp = os.path.join(root, m)
    if not os.path.isdir(mp):
        return 0, metas, skipped
    for rev in sorted(os.listdir(mp)):
        rp = os.path.join(mp, rev)
        if not os.path.isdir(rp):
            continue
        meta = {}
        mf = os.path.join(rp, 'model_meta.json')
        if os.path.exists(mf):
            meta = json.load(open(mf))
        meta.update(model_dir=m, revision_dir=rev)
        for k in ('framework', 'languages', 'training_datasets', 'modalities'):
            if k in meta:
                meta[k] = json.dumps(meta[k])
        metas.append(meta)
        for f in os.listdir(rp):
            if f == 'model_meta.json' or not f.endswith('.json'):
                continue
            try:
                d = json.load(open(os.path.join(rp, f)))
            except Exception as e:
                skipped.append((m, rev, f, str(e)))
                continue
            for split, lst in d.get('scores', {}).items():
                for e in lst:
                    spe = e.get('scores_per_experiment')
                    ms = e.get('main_score')
                    rep_sd = None
                    if spe and ms is not None:
                        mk = [k for k, v in e.items() if v == ms and k != 'main_score']
                        if mk and all(isinstance(x, dict) and mk[0] in x for x in spe) and len(spe) > 1:
                            rep_sd = float(np.std([x[mk[0]] for x in spe], ddof=1))
                    rows.append(dict(model_dir=m, revision_dir=rev, task=d.get('task_name', f[:-5]),
                                     split=split, hf_subset=e.get('hf_subset'), main_score=ms,
                                     evaluation_time=d.get('evaluation_time'), mteb_version=d.get('mteb_version'),
                                     n_rep=len(spe) if spe else 0, rep_sd=rep_sd))
    if rows:
        sh = os.path.join(out, 'shards'); os.makedirs(sh, exist_ok=True)
        pd.DataFrame(rows).to_parquet(os.path.join(sh, m + '.parquet'))
    return len(rows), metas, skipped


if __name__ == '__main__':
    from multiprocessing import Pool
    models = sorted(os.listdir(root))
    nrows, metas, skipped = 0, [], []
    with Pool(2) as pool:
        for i, (r_, m_, s_) in enumerate(pool.imap(do_model, models, chunksize=4)):
            nrows += r_; metas += m_; skipped += s_
            if i % 50 == 0:
                print('models done', i, 'rows', nrows, flush=True)
    import glob
    df = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(out, 'shards', '*.parquet')))], ignore_index=True)
    for c in ('model_dir', 'revision_dir', 'task', 'split', 'hf_subset', 'mteb_version'):
        df[c] = df[c].astype('category')
    df.to_parquet(os.path.join(out, 'mteb_long.parquet'))
    mdf = pd.DataFrame(metas)
    for c in mdf.columns:
        if mdf[c].dtype == object:
            mdf[c] = mdf[c].map(lambda v: None if v is None else (v if isinstance(v, str) else json.dumps(v)))
    mdf.to_parquet(os.path.join(out, 'mteb_models.parquet'))
    print('rows', len(df), 'models', df.model_dir.nunique(), 'tasks', df.task.nunique(), 'skipped', len(skipped))
    for s in skipped[:10]:
        print('skipped', s)

    import mteb
    trows = []
    for t in sorted(df.task.unique()):
        try:
            md = mteb.get_task(t).metadata
            trows.append(dict(task=t, type=md.type, category=md.category, langs=json.dumps(sorted(md.eval_langs if isinstance(md.eval_langs, list) else sum(md.eval_langs.values(), []))),
                              domains=json.dumps(md.domains or []), main_score_name=md.main_score, eval_splits=json.dumps(md.eval_splits)))
        except Exception as e:
            trows.append(dict(task=t, type=None))
    pd.DataFrame(trows).to_parquet(os.path.join(out, 'mteb_tasks.parquet'))
    print('tasks with metadata', sum(r['type'] is not None for r in trows), 'of', len(trows))
