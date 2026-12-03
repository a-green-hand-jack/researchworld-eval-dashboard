"""Task metadata from mteb 2.x (run in a venv with mteb>=2.6), to cover task names absent from mteb 1.38.41.
usage: python task_meta_v2.py <out.parquet>"""
import sys, mteb, pandas as pd
rows = []
for t in mteb.get_tasks(exclude_superseded=False):
    m = t.metadata
    rows.append(dict(task=m.name, type=m.type, main_score=m.main_score, eval_splits=list(m.eval_splits),
                     modalities=list(m.modalities or []), n_langs=len(m.languages or []), domains=list(m.domains or [])))
pd.DataFrame(rows).to_parquet(sys.argv[1]); print(len(rows), mteb.__version__)
