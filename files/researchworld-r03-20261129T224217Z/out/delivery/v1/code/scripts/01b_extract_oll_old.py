"""Extract the Open LLM Leaderboard v1 per-model result files (open-llm-leaderboard-old/results,
pinned dataset commit 23474373f8874f9057d23b97e5a41e911d2721c5) into one table: models x 62 harness tasks.
Usage: python scripts/01b_extract_oll_old.py <results dir> <out parquet>
Per-task score: arc, hellaswag -> acc_norm; mmlu subjects, winogrande, gsm8k -> acc; truthfulqa -> mc2.
If a model has several result files, the latest file (by timestamp in its name) with all 62 tasks is kept.
"""
import os, sys, json, re
import pandas as pd

root, out = sys.argv[1], sys.argv[2]
METRIC = {'arc:challenge': 'acc_norm', 'hellaswag': 'acc_norm', 'truthfulqa:mc': 'mc2'}
rows, nfiles, nbad = [], 0, 0
for org in sorted(os.listdir(root)):
    op = os.path.join(root, org)
    if not os.path.isdir(op):
        continue
    for mod in sorted(os.listdir(op)):
        mp = os.path.join(op, mod)
        if not os.path.isdir(mp):
            continue
        best = None
        for f in sorted(os.listdir(mp)):
            m = re.match(r'results_(.*)\.json', f)
            if not m:
                continue
            nfiles += 1
            try:
                d = json.load(open(os.path.join(mp, f)))
            except Exception:
                nbad += 1; continue
            res = d.get('results', {})
            vals = {}
            for k, v in res.items():
                if k == 'all' or not k.startswith('harness|'):
                    continue
                t = k.split('|')[1]
                key = METRIC.get(t, 'acc')
                if key in v:
                    vals[t] = v[key]
            if len(vals) == 62:
                cg = d.get('config_general', {})
                best = dict(model=f'{org}/{mod}', date=m.group(1), model_sha=cg.get('model_sha'), model_size=cg.get('model_size'),
                            model_dtype=cg.get('model_dtype'), eval_time=cg.get('total_evaluation_time_secondes'), **vals)
        if best:
            rows.append(best)
df = pd.DataFrame(rows)
df.to_parquet(out)
print('files', nfiles, 'unreadable', nbad, 'models with all 62 tasks', len(df), 'columns', df.shape[1])
