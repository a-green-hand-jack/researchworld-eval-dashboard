"""Score configs of one shard on the whole pool; one .npy (1000x10 float32 letter logits) per config. Resumable.
Usage: run_shard.py MODEL_DIR POOL CONFIGS OUTDIR SHARD NSHARDS THREADS"""
import sys, os, json, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llmscore import Scorer
mdir, pool_p, cfg_p, outdir, shard, nshard, thr = sys.argv[1:8]
shard, nshard, thr = int(shard), int(nshard), int(thr)
os.makedirs(outdir, exist_ok=True)
pool = pd.read_parquet(pool_p); cfgs = json.load(open(cfg_p))
qs = [(r.question, list(r.options)) for r in pool.itertuples()]
sc = Scorer(mdir, threads=thr)
for i, c in enumerate(cfgs):
    if i % nshard != shard: continue
    f = f"{outdir}/{c['name']}.npy"
    if os.path.exists(f): continue
    c = dict(c); c["demos"] = [(qs[j][0], qs[j][1], int(pool.answer_index[j])) for j in c["demos"]]
    t = time.time(); R = sc.score(c, qs, batch=16)
    np.save(f + ".tmp.npy", R); os.replace(f + ".tmp.npy", f)
    acc = np.mean([np.nanargmax(R[k]) == pool.answer_index[k] for k in range(len(qs))])
    print(f"HUTIAN_PROGRESS {c['name']} acc={acc:.3f} secs={time.time()-t:.0f}", flush=True)
