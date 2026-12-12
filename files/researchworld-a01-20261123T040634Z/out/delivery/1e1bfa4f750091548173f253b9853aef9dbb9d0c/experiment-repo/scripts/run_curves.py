"""Budget curves on a fine grid of caps (0.25 ... 16 sigma), own or common incumbent, all rules (+ meanh on m39).
usage: run_curves.py BOARD MODE OUT.csv [shard n_shards] [draws=60] [ntargets=10] [ms=5,9,15,25,41,57]
BOARD: helmsub (the E2 random subsets, same draws and targets as run_e2_helm.py) | helm (full board, all 79 models as targets) | m6raw | m39 (top-30 by the hierarchical official score, as run_e2_ollb.py).
MODE: own (rivals = all other models) | common (rivals = 5 best other models under the board's official rule)."""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from lbprice.curves import run_curves, RULES_C
from lbprice.boards import load_helm, load_ollb
board, mode, out = sys.argv[1:4]
shard, ns = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else (0, 1)
rows = []; t0 = time.time()
if board == "helmsub":
    draws = int(sys.argv[6]) if len(sys.argv) > 6 else 60
    ntar = int(sys.argv[7]) if len(sys.argv) > 7 else 10
    MS = tuple(int(x) for x in sys.argv[8].split(",")) if len(sys.argv) > 8 else (5, 9, 15, 25, 41, 57)
    SEED = 20260101
    S0 = pd.read_csv("data_proc/helm_mmlu_em.csv", index_col=0).values * 100.0
    jobs = [(m, d) for m in MS for d in range(1 if m == 57 else draws)]
    for k, (m, d) in enumerate(jobs):
        if k % ns != shard: continue
        rng = np.random.default_rng([SEED, m, d])
        cols = np.sort(rng.choice(S0.shape[1], m, replace=False)) if m < 57 else np.arange(57)
        S = S0[:, cols]; sig = S.std(axis=0)
        Aoff = S.mean(axis=1); order = np.argsort(-Aoff, kind="stable"); targets = order[[1, 2, 3, 4, 5, 7, 10, 15, 20, 30]][:ntar]
        rows += run_curves(S, targets, sig, 100.0, mode, Aoff, tl=20.0, meta=dict(board="helm", draw=d, m_sub=m, cols=" ".join(map(str, cols))))
        print(f"m={m} d={d} rows={len(rows)} t={time.time()-t0:.0f}", flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)
else:
    if board == "helm":
        b = load_helm(); top = list(range(len(b["names"]))); wh = None
    else:
        b = load_ollb(board); wh = b.get("w_h")
        top = list(np.argsort(-load_ollb("m39")["official"], kind="stable")[:30])
    S = b["S"]; sig = S.std(axis=0); rules = RULES_C + (["meanh"] if wh is not None else [])
    # DONE_FROM=file.csv: skip the targets (models) already priced in that file (a resumed or re-sharded run; the output is a separate file)
    done = set(pd.read_csv(os.environ["DONE_FROM"], usecols=["model"]).model) if os.environ.get("DONE_FROM") else set()
    todo = [t for t in top if b["names"][t] not in done]
    for i, t in enumerate(todo):
        if i % ns != shard: continue
        rows += run_curves(S, [t], sig, 100.0, mode, b["official"], rules=rules, tl=30.0, wh=wh,
                           meta=dict(board=board, model=b["names"][t], rank_official=int(np.argsort(-b["official"], kind="stable").tolist().index(t)) + 1))
        print(board, t, len(rows), round(time.time() - t0), flush=True)
        pd.DataFrame(rows).to_csv(out, index=False)
print("done", len(rows), round(time.time() - t0))
