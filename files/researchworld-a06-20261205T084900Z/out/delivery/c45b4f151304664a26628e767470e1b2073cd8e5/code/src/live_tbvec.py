"""Truth-block correctness vectors of the live arm (E9), for paired inference over the 300 truth questions.
For each live run (n, seed) the delivered config's correctness on the fixed truth block, and the untuned baseline's (src/live_base.py's config). The tuned vector is read
from the live_opt cache when present, else rescored with the same model and the same deterministic scorer (llmscore.Scorer).
Usage: live_tbvec.py MODEL POOL LIVEDIR OUT_DIR TAG [TAG ...]    (TAG = live_n60_seed0 ... or 'base')  -> OUT_DIR/<TAG>.npy (300 values in {0,1})"""
import sys, os, json, hashlib, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llmscore import Scorer
mdir, pool_p, live, out = sys.argv[1:5]; tags = sys.argv[5:]
os.makedirs(out, exist_ok=True)
pool = pd.read_parquet(pool_p); qs = [(r.question, list(r.options)) for r in pool.itertuples()]; ans = pool.answer_index.values
nonR = np.flatnonzero(~pool.is_reservoir.values); TB = np.random.default_rng(0).choice(nonR, 300, replace=False)
sc = None


def score(cfg):
    global sc
    if sc is None: sc = Scorer(mdir, threads=int(os.environ.get("THREADS", 4)), low_memory=False)
    c = dict(cfg); c["demos"] = [(qs[j][0], qs[j][1], int(ans[j])) for j in cfg["demos"]]
    R = sc.score(c, [qs[j] for j in TB], batch=16)
    return np.array([np.nanargmax(R[i]) == ans[TB[i]] for i in range(len(TB))], float)


for tag in tags:
    f = f"{out}/{tag}.npy"
    if os.path.exists(f): continue
    if tag == "base":
        cfg = dict(system="Answer the multiple-choice question with the letter of the correct option only.", style="dot", ans="the_answer_is", demos=[])
        v = score(cfg)
    else:
        z = np.load(f"{live}/{tag}_trace.npz"); r = json.load(open(f"{live}/{tag}.json")); sel = json.loads(str(z["cfgs"]))[r["sel"]]
        assert (z["TB"] == TB).all()
        key = hashlib.sha1(json.dumps([sel, [int(i) for i in TB]], sort_keys=True).encode()).hexdigest()[:16]
        cf = f"/hutian/work/live/cache/{tag}_{key}.npy"
        v = np.load(cf) if os.path.exists(cf) else score(sel)
        assert abs(v.mean() - r["fresh"]) < 1e-9, (tag, v.mean(), r["fresh"])
    np.save(f, v); print("saved", tag, v.mean(), flush=True)
