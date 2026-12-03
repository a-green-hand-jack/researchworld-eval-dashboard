"""Score the question x config matrix of Arm B: letter logits of every (question, config) pair, cached in blocks.
Idempotent: existing blocks are skipped, so a job can be restarted. Usage:
  python score_matrix.py --model MODEL --quant w8|f --out DIR --jobs J --job j [--cfgs 0,1,2] [--maxsec S]"""
import argparse, os, sys, time, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scorer import Scorer, fmt_demo
from rwe.menu import build_pools, build_menu, demos_for, INSTR

ap = argparse.ArgumentParser()
ap.add_argument("--model"); ap.add_argument("--quant", default="w8"); ap.add_argument("--out")
ap.add_argument("--parquet", default="/hutian/work/data/mmlu-pro/data/test-00000-of-00001.parquet")
ap.add_argument("--lengths", default="/hutian/work/pool_lengths.csv")
ap.add_argument("--jobs", type=int, default=1); ap.add_argument("--job", type=int, default=0)
ap.add_argument("--cfgs", default=""); ap.add_argument("--maxsec", type=float, default=3.4 * 3600)
ap.add_argument("--block", type=int, default=250); ap.add_argument("--bs", type=int, default=24)
ap.add_argument("--limit_blocks", type=int, default=0); ap.add_argument("--reverse", action="store_true")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
df, pools = build_pools(a.parquet, a.lengths)
menu = build_menu()
order = np.concatenate([pools["O"], pools["W"]])          # questions: first the oracle pool, then the working pool
items = [(df.question[i], list(df.options[i])) for i in order]
nblk = len(order) // a.block
if a.limit_blocks: nblk = a.limit_blocks
ids = [int(x) for x in a.cfgs.split(",")] if a.cfgs else list(range(len(menu)))
ids = ids[a.job::a.jobs]
if a.reverse: ids = ids[::-1]
S = Scorer(a.model, quant=False if a.quant == "f" else a.quant, chat=False)
t0 = time.time()
for cid in ids:
    todo = [b for b in range(nblk) if not os.path.exists(f"{a.out}/c{cid:03d}_b{b:02d}.npy")]
    if not todo: continue
    c = menu[cid]
    prefix = INSTR[c["instr"]] + "".join(fmt_demo(df.question[i], list(df.options[i]), int(df.answer_index[i]), c["fmt"]) for i in demos_for(c, df, pools))
    pc = S.prefix_cache(prefix)
    for b in todo:
        if os.path.exists(f"{a.out}/c{cid:03d}_b{b:02d}.npy"): continue
        if a.reverse:   # extra workers claim blocks with lock files so they do not collide with each other
            try: os.close(os.open(f"{a.out}/c{cid:03d}_b{b:02d}.lock", os.O_CREAT | os.O_EXCL))
            except FileExistsError: continue
        if time.time() - t0 > a.maxsec:
            print("time limit reached", flush=True); sys.exit(0)
        t = time.time()
        lg = S.score(prefix, items[b * a.block:(b + 1) * a.block], bs=a.bs, pc=pc, fmt=c["fmt"])
        np.save(f"{a.out}/c{cid:03d}_b{b:02d}.npy.tmp.npy", lg.astype(np.float32))
        os.replace(f"{a.out}/c{cid:03d}_b{b:02d}.npy.tmp.npy", f"{a.out}/c{cid:03d}_b{b:02d}.npy")
        print(f"cfg {cid} blk {b} {time.time() - t:.0f}s prefix {pc[0]} tok", flush=True)
print("DONE", flush=True)
