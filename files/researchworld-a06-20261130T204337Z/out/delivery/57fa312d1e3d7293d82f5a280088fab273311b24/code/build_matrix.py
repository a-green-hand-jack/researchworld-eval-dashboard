"""Score pool items under configurations; one npy of (items, 10) letter logits per (config, block of 200 items).
usage: build_matrix.py MODEL_DIR OUT_DIR CFG_LO CFG_HI BLOCK_LO BLOCK_HI [THREADS]   (ranges inclusive-exclusive)
   or  build_matrix.py MODEL_DIR OUT_DIR c1,c2,... - BLOCK_LO BLOCK_HI [THREADS]"""
import sys, os, json, time, resource, numpy as np, torch
sys.path.insert(0, "/hutian/repo/code")
from scorer import Scorer
from configs import *
model, out = sys.argv[1], sys.argv[2]
if "," in sys.argv[3]:          # explicit configuration list: CFG_LIST(c1,c2,..) - BLOCK_LO BLOCK_HI
    clist = [int(x) for x in sys.argv[3].split(",")]
    b0, b1 = int(sys.argv[5]), int(sys.argv[6])
else:
    clist = list(range(int(sys.argv[3]), int(sys.argv[4])))
    b0, b1 = int(sys.argv[5]), int(sys.argv[6])
thr = int(sys.argv[7]) if len(sys.argv) > 7 else 4
BLK = 200
os.makedirs(out, exist_ok=True)
pool = json.load(open("/hutian/repo/results/pool.json"))
df = load_test().iloc[pool["row"]].reset_index(drop=True)
S = Scorer(model, dtype=torch.float32, threads=thr)
vp = val_demo_pool(100, lens=lambda t: S.tok(t).input_ids)
cfgs = config_list() + widening_list()     # ids 0-59 the grid, 60-71 the widening block
for c in clist:
    cfg = cfgs[c]
    prefix = build_prefix(cfg, vp)
    ids = S.ids_space if FORMATS[cfg["fmt"]][2] == "space" else S.ids_nospace
    for b in range(b0, b1):
        f = f"{out}/logits_c{c:02d}_b{b:02d}.npy"
        if os.path.exists(f):
            continue
        d = df.iloc[b * BLK:(b + 1) * BLK]
        t = time.time()
        lg = S.score(prefix, [item_text(r, cfg) for r in d.itertuples()], ids)
        lg = unpermute(lg, [len(o) for o in d.options], cfg)
        np.save(f + ".tmp.npy", lg); os.replace(f + ".tmp.npy", f)
        print(f"cfg {c} {cfg['name']} block {b} {len(d)} items {time.time()-t:.0f}s peak_rss {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}MB", flush=True)
