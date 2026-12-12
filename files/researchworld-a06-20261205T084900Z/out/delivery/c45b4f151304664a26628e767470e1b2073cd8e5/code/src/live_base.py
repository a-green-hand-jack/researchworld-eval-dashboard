"""Fresh accuracy of the untuned baseline instruction of live_opt.py on its fixed 300-question truth block (same TB as every live run).
Usage: live_base.py MODEL POOL OUT_CSV [threads]"""
import sys, os, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llmscore import Scorer
mdir, pool_p, out = sys.argv[1:4]; thr = int(sys.argv[4]) if len(sys.argv) > 4 else 4
pool = pd.read_parquet(pool_p); qs = [(r.question, list(r.options)) for r in pool.itertuples()]; ans = pool.answer_index.values
nonR = np.flatnonzero(~pool.is_reservoir.values); TB = np.random.default_rng(0).choice(nonR, 300, replace=False)
sc = Scorer(mdir, threads=thr, low_memory=False)
cfg = dict(system="Answer the multiple-choice question with the letter of the correct option only.", style="dot", ans="the_answer_is", demos=[])
R = sc.score(cfg, [qs[j] for j in TB], batch=16)
c = np.array([np.nanargmax(R[i]) == ans[TB[i]] for i in range(len(TB))], float)
pd.DataFrame([dict(base_fresh=c.mean(), n_tb=len(TB))]).to_csv(out, index=False); print("base_fresh", c.mean(), flush=True)
