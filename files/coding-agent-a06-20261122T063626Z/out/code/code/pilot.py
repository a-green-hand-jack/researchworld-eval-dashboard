import sys, time, json, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from engine import *; from configs import *
t = pd.read_parquet("/work/data/mmlu_pro/data/test-00000-of-00001.parquet")
rng = np.random.default_rng(12345)
perm = rng.permutation(len(t))            # perm[:1500] = evaluation pool (see make_pool.py); pilot uses perm[-100:]
pilot = t.iloc[perm[-100:]]
S = Scorer("/work/models/Qwen2.5-1.5B-Instruct", threads=4)
qids = [S.encode_q(r.question, list(r.options)) for r in pilot.itertuples()]
nopt = np.array([len(o) for o in pilot.options]); y = pilot.answer_index.values
v = demo_pool(); sets = demo_sets()
cells = [(1,0),(0,0),(2,0),(5,0),(1,3),(1,7),(4,5),(6,6)]
for (i,d) in cells:
    t0 = time.time(); lg, P = S.score(prefix_text(i,d,v,sets), qids)
    l2 = lg.copy()
    for r,k in enumerate(nopt): l2[r,k:] = -1e9
    print(f"instr {i} demos {d} prefix_tokens {P} acc {(l2.argmax(1)==y).mean():.2f} time {time.time()-t0:.0f}s", flush=True)
