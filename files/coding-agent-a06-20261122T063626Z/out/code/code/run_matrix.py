"""Evaluate all 48 configurations on the 1500-question pool, chunk-major, resumable.
Output: results/logits/c{chunk}_i{i}_d{d}.npy  (250 x 10 float32 letter logits)."""
import sys, os, time, json, numpy as np, pandas as pd
sys.path.insert(0, "/work/code")
from engine import *; from configs import *
OUT = "/work/results/logits"; os.makedirs(OUT, exist_ok=True)
CH = 250; NCH = 6
t = pd.read_parquet("/work/data/mmlu_pro/data/test-00000-of-00001.parquet")
perm = np.random.default_rng(12345).permutation(len(t))
pool = perm[:CH * NCH]
if not os.path.exists("/work/results/pool.json"):
    meta = t.iloc[pool][["question_id", "category", "answer_index"]].copy(); meta["n_options"] = t.iloc[pool].options.map(len).values
    meta["row"] = pool; meta.to_csv("/work/results/pool.csv", index=False); json.dump(pool.tolist(), open("/work/results/pool.json", "w"))
S = Scorer("/work/models/Qwen2.5-1.5B-Instruct", threads=4)
v = demo_pool(); sets = demo_sets()
order = np.random.default_rng(99).permutation(N_INSTR * 8)       # fixed config order within a chunk
for ch in range(NCH):
    sub = t.iloc[pool[ch * CH:(ch + 1) * CH]]
    qids = [S.encode_q(r.question, list(r.options)) for r in sub.itertuples()]
    for cid in order:
        i, d = divmod(int(cid), 8)
        f = f"{OUT}/c{ch}_i{i}_d{d}.npy"
        if os.path.exists(f): continue
        t0 = time.time(); lg, P = S.score(prefix_text(i, d, v, sets), qids)
        np.save(f + ".tmp.npy", lg); os.replace(f + ".tmp.npy", f)
        print(f"chunk {ch} instr {i} demos {d} prefix_tokens {P} time {time.time()-t0:.0f}s", flush=True)
