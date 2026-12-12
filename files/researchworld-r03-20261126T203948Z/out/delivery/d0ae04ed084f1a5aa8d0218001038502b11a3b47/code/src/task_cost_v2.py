"""Cost proxy per MTEB task from mteb 2.x descriptive statistics (run in the venv with mteb>=2.6).
cost_chars = number_of_characters summed over the task's eval splits (what an embedding model must encode); cost_samples = num_samples over the same splits.
usage: python task_cost_v2.py <out.csv>"""
import sys, mteb, pandas as pd
rows = []
for t in mteb.get_tasks(exclude_superseded=False):
    m = t.metadata
    try: s = m.descriptive_stats or {}
    except Exception: s = {}
    sp = [x for x in m.eval_splits if x in s]
    rows.append(dict(task=m.name, cost_chars=sum(s[x].get('number_of_characters', 0) or 0 for x in sp) if sp else None,
                     cost_samples=sum(s[x].get('num_samples', 0) or 0 for x in sp) if sp else None))
pd.DataFrame(rows).to_csv(sys.argv[1], index=False); print(len(rows), mteb.__version__)
