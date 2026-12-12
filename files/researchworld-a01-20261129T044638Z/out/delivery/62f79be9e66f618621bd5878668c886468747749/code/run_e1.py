"""E1: price of first place per (board, rule, target).  Usage: run_e1.py BOARD OUTDIR [rules...]
BOARD in {helm, olb_norm, olb_raw, olb_norm_all}.  Writes OUTDIR/e1_<board>_<rule>_<mode>.csv  (mode own | common)."""
import sys, os, time, json
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv

board_name, outdir = sys.argv[1], sys.argv[2]
rules = sys.argv[3:] or ["mean", "zmean", "geo", "median", "min", "borda", "plural", "copeland"]
TOPK_TARGETS = {"helm": 79, "olb": 30}
TOPK_INCUMB = {"helm": 10, "olb": 30}
os.makedirs(outdir, exist_ok=True)

def load():
    if board_name == "helm": return boards.helm()
    if board_name == "olb_norm": B = boards.olb(True)
    elif board_name == "olb_raw": B = boards.olb(False)
    elif board_name == "olb_sub": return boards.olb_sub()
    elif board_name == "olb_norm_all": B = boards.olb(True, "all")
    else: raise SystemExit("unknown board")
    return B

B = load()
if board_name.startswith("olb") and not board_name.endswith("_all"):
    B = boards.restrict(B, B["eligible"])
S = B["S"]; off = B["official"]
order = np.argsort(-off, kind="stable")
fam = "helm" if board_name == "helm" else "olb"
targets = order[:TOPK_TARGETS[fam]]
incumb = order[:TOPK_INCUMB[fam]]

RANK_RULES = ("borda", "plural", "copeland")
def targets_for(name):
    """rank-based rules need a MILP per solve: all top-30 targets, then every 3rd rank beyond (HELM only)"""
    if name in RANK_RULES and fam == "helm": return np.r_[order[:30], order[30::3]]
    return targets

def one(args):
    name, t, mode = args
    t0 = time.time()
    if mode == "own":
        r = prices.price_row(S, t, name, Sfull=S, tl=120)
    else:
        idx = np.r_[[i for i in incumb if i != t], t].astype(int)
        r = prices.price_row(S[idx], len(idx) - 1, name, Sfull=S, frontier=False, tl=120)
    r.update(board=board_name, rule=name, mode=mode, target=B["models"][t], target_idx=int(t),
             official_rank=int(np.flatnonzero(order == t)[0]) + 1, official_score=float(off[t]), secs=time.time() - t0)
    return r

if __name__ == "__main__":
    print(board_name, S.shape, "targets", len(targets), flush=True)
    with Pool(int(os.environ.get("NPROC", 2))) as pool:
        for name in rules:
            for mode in ("own", "common"):
                f = f"{outdir}/e1_{board_name}_{name}_{mode}.csv"
                if os.path.exists(f): continue
                t0 = time.time()
                rows = pool.map(one, [(name, int(t), mode) for t in targets_for(name)], chunksize=1)
                pd.DataFrame(rows).to_csv(f, index=False)
                print(name, mode, round(time.time() - t0), "s", flush=True)
