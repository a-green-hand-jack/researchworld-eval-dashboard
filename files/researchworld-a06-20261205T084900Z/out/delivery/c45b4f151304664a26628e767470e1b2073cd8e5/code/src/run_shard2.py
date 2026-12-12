"""Score configs on the whole pool, in generator-interleaved order, with chunk checkpoints (one .npy of 1000x10 float32 letter
logits per config, assembled from chunks of CH questions). Worker w of W takes the configs at positions p = w (mod W) of the
interleaved order (Ti00, Tf00, P00, D00, Ti01, ...), so any prefix of the order is generator-balanced and the matrix may be
stopped at any round. Resumable at chunk level. Configs already scored by run_shard.py (OLDDIR/<name>.npy as a file) or listed in
SKIP (comma separated names, in flight in old jobs) are not redone.
With env CLAIM=1 the static split is replaced by dynamic claiming (mkdir OUTDIR/claims/<name>, atomic), over the generators in env
GENS (comma separated, default all) in interleaved order, up to the per-generator index KMAX (env, default all): the configs of
generators that are behind are scored first, whichever worker is free (REVERSE=1: from the far end of the order, away from static workers). Delete a claim dir to hand a config back.
Usage: run_shard2.py MODEL_DIR POOL CONFIGS OUTDIR OLDDIR WORKER NWORKERS THREADS [SKIP]"""
import sys, os, json, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from llmscore import Scorer
mdir, pool_p, cfg_p, outdir, olddir, w, W, thr = sys.argv[1:9]
skip = set(sys.argv[9].split(",")) if len(sys.argv) > 9 else set()
w, W, thr = int(w), int(W), int(thr)
CH = 125
os.makedirs(outdir + "/parts", exist_ok=True)
pool = pd.read_parquet(pool_p); cfgs = json.load(open(cfg_p))
qs = [(r.question, list(r.options)) for r in pool.itertuples()]
gens = []
for c in cfgs:
    if c["gen"] not in gens: gens.append(c["gen"])
by = {g: [c for c in cfgs if c["gen"] == g] for g in gens}
CLAIM = os.environ.get("CLAIM") == "1"
use = os.environ.get("GENS", ",".join(gens)).split(","); kmax = int(os.environ.get("KMAX", "100000"))
order = [by[g][j] for j in range(min(kmax, max(map(len, by.values())))) for g in gens if g in use and j < len(by[g])]
if os.environ.get("REVERSE") == "1": order = order[::-1]     # claim from the far end, away from the static workers' prefix
if CLAIM: os.makedirs(outdir + "/claims", exist_ok=True)
sc = Scorer(mdir, threads=thr)
for p, c in enumerate(order):
    if not CLAIM and p % W != w: continue
    nm = c["name"]; f = f"{outdir}/{nm}.npy"
    if os.path.isfile(f) or os.path.isfile(f"{olddir}/{nm}.npy") or nm in skip: continue
    if CLAIM:
        try: os.mkdir(f"{outdir}/claims/{nm}")
        except FileExistsError: continue
    c = dict(c); c["demos"] = [(qs[j][0], qs[j][1], int(pool.answer_index[j])) for j in c["demos"]]
    t = time.time()
    for a in range(0, len(qs), CH):
        pf = f"{outdir}/parts/{nm}_{a:04d}.npy"
        if os.path.exists(pf): continue
        R = sc.score(c, qs[a:a + CH], batch=16)
        np.save(pf + ".tmp.npy", R); os.replace(pf + ".tmp.npy", pf)
    R = np.concatenate([np.load(f"{outdir}/parts/{nm}_{a:04d}.npy") for a in range(0, len(qs), CH)])
    np.save(f + ".tmp.npy", R); os.replace(f + ".tmp.npy", f)
    for a in range(0, len(qs), CH): os.remove(f"{outdir}/parts/{nm}_{a:04d}.npy")
    acc = np.mean([np.nanargmax(R[k]) == pool.answer_index[k] for k in range(len(qs))])
    print(f"HUTIAN_PROGRESS {nm} acc={acc:.3f} secs={time.time()-t:.0f}", flush=True)
