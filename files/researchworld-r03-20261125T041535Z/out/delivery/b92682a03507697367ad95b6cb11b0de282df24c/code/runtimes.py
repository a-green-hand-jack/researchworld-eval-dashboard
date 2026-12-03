"""Measured wall-clock of every delivered run -> results/runtimes.csv (one row per stage, source, condition) and results/runtimes_by_stage.csv (one row per stage, source): n_jobs, median / total / min / max seconds of one outer-fold job
(`meta['runtime']` written by the run_* script itself, from the pickles that feed the delivered CSVs). Wall-clock on a shared host at load ~1 per core; one job uses about one CPU."""
import os, re, glob, pickle, numpy as np, pandas as pd
RES = '/hutian/data/results'; OUT = os.path.join(os.path.dirname(__file__), '..', 'results')
STAGE = {'c': ('second grid', 'run_cond.py'), 'dec': ('decision', 'run_decision.py'), 'st': ('stability', 'run_stability.py'), 'ad': ('adaptive', 'run_adaptive.py'), 'main': ('main grid', 'run_main.py'), 'cd': ('co-design', 'run_codesign.py')}
def main():
    rows = []
    for f in sorted(glob.glob(f'{RES}/*.pkl')):
        b = os.path.basename(f)[:-4]
        if 'quick' in b: continue
        m = re.fullmatch(r'(?:(c|dec|st|ad|cd)_)?(mteb|ollb)_(.+?)(?:_(\d+))?', b)
        if not m: continue
        pre, data, cond, o = m.groups(); pre = pre or 'main'
        if pre == 'st': cond = 'all'
        if pre == 'main': cond = cond + ('' if o is None else '')   # scheme lofo|iid|temporal|topq
        rt = pickle.load(open(f, 'rb'))['meta'].get('runtime')
        if rt is None: continue
        rows.append(dict(stage=STAGE[pre][0], script=STAGE[pre][1], source='mteb' if data == 'mteb' else 'ollb1', cond=cond if pre != 'main' else cond.split('_')[0], outer=o, seconds=float(rt)))
    d = pd.DataFrame(rows)
    g = d.groupby(['stage', 'script', 'source', 'cond']).seconds.agg(n_jobs='count', median_seconds='median', total_seconds='sum', min_seconds='min', max_seconds='max').reset_index()
    g.round(1).to_csv(f'{OUT}/runtimes.csv', index=False)
    o = d.groupby(['stage', 'source']).seconds.agg(n_jobs='count', median_seconds='median', total_seconds='sum', min_seconds='min', max_seconds='max').reset_index()
    o.round(1).to_csv(f'{OUT}/runtimes_by_stage.csv', index=False)   # medians over all jobs of a stage and source (runtimes.csv rows are per condition: do not sum these two files)
    t = d.groupby(['source']).seconds.sum() / 3600; print(g.groupby('stage').total_seconds.sum().round(0).to_dict(), 'hours by source', t.round(1).to_dict(), 'total h', round(d.seconds.sum() / 3600, 1))
if __name__ == '__main__': main()
