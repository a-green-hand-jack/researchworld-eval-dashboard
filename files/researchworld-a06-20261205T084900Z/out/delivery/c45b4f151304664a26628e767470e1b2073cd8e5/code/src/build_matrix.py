"""Assemble the real-arm correctness matrix from the per-config letter-logit files written by run_shard.py.
Usage: build_matrix.py POOL_PARQUET CONFIGS_JSON LOGIT_DIR[:LOGIT_DIR2...] OUTDIR [REF_CONFIGS_JSON]   (a config file found in several dirs: the first wins)
Writes OUTDIR/pool_matrix.npz (X: pool question x config uint8 correctness, config generator labels, demo lists,
reservoir R, locality similarity used by the greedy replay, reference config index) and OUTDIR/config_acc.csv.
Configs without a logit file are an error unless partial runs are wanted (--allow-missing in env ALLOW_MISSING=1)."""
import sys, os, json, re, numpy as np, pandas as pd
pool_p, cfg_p, ldir, outdir = sys.argv[1:5]
ref_p = sys.argv[5] if len(sys.argv) > 5 else None
pool = pd.read_parquet(pool_p); cfgs = json.load(open(cfg_p))
if ref_p: cfgs = cfgs + json.load(open(ref_p))
ans = pool.answer_index.values; N = len(pool)
cols, keep = [], []
for i, c in enumerate(cfgs):
    f = next((f"{d}/{c['name']}.npy" for d in ldir.split(":") if os.path.isfile(f"{d}/{c['name']}.npy")), None)
    if f is None:
        if os.environ.get("ALLOW_MISSING"): continue
        raise SystemExit(f"missing {f}")
    R = np.load(f); assert R.shape == (N, 10)
    pred = np.nanargmax(np.where(np.isnan(R), -np.inf, R), 1)
    cols.append((pred == ans).astype(np.uint8)); keep.append(i)
X = np.stack(cols, 1); cfgs = [cfgs[i] for i in keep]
gen = np.array([c["gen"] for c in cfgs]); names = [c["name"] for c in cfgs]
demos = [list(c["demos"]) for c in cfgs]
R = np.flatnonzero(pool.is_reservoir.values)


def toks(c):
    t = set(re.findall(r"[a-z']+", c["system"].lower())); t |= {f"style:{c['style']}", f"ans:{c['ans']}"}
    t |= {f"demo:{j}" for j in c["demos"]}
    return t
T = [toks(c) for c in cfgs]
sim = np.array([[len(a & b) / len(a | b) for b in T] for a in T])
ref = names.index("Z0") if "Z0" in names else -1
np.savez(f"{outdir}/pool_matrix.npz", X=X, gen=gen, demos=np.array(demos, dtype=object), R=R, names=np.array(names),
         sim=sim, ref=ref)
acc = pd.DataFrame(dict(name=names, gen=gen, acc=X.mean(0), n_demo=[len(d) for d in demos]))
acc.to_csv(f"{outdir}/config_acc.csv", index=False)
print(X.shape, acc.groupby("gen").acc.agg(["count", "mean", "std", "min", "max"]).round(3).to_string())
