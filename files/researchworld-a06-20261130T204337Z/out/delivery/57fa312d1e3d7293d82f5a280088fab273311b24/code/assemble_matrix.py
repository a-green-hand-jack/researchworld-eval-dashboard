"""Assemble the item x configuration matrices from the per-block letter logits.
usage: [WIDE=1] assemble_matrix.py MATRIX_DIR OUT.npz [N_BLOCKS]  -> logits (P,K,10) float16 view, correct (P,K) uint8, pool rows"""
import sys, os, json, numpy as np
sys.path.insert(0, "/hutian/repo/code")
from configs import *
d, out = sys.argv[1], sys.argv[2]
nb = int(sys.argv[3]) if len(sys.argv) > 3 else 10
pool = json.load(open("/hutian/repo/results/pool.json"))
df = load_test().iloc[pool["row"]].reset_index(drop=True)
K = len(config_list()) + (len(widening_list()) if os.environ.get('WIDE') else 0)   # WIDE=1: also the widening block (ids 60-71)
n = min(len(df), nb * 200)
lg = np.zeros((n, K, 10), np.float32)
have = np.zeros((n, K), bool)      # blocks not (yet) computed stay 255 in `correct`
for c in range(K):
    for b in range(nb):
        f = f"{d}/logits_c{c:02d}_b{b:02d}.npy"
        if os.path.exists(f):
            lg[b * 200:(b + 1) * 200, c] = np.load(f); have[b * 200:(b + 1) * 200, c] = True
nopt = np.array([len(o) for o in df.options[:n]])
mask = np.arange(10)[None, :] < nopt[:, None]
masked = np.where(mask[:, None, :], lg, -np.inf)
pred = masked.argmax(2)
correct = (pred == df.answer_index.values[:n, None]).astype(np.uint8)
correct[~have] = 255
np.savez_compressed(out, correct=correct, logits=lg.astype(np.float16), answer_index=df.answer_index.values[:n],
                    category=df.category.values[:n].astype(str), question_id=np.array(pool["question_id"][:n]))
print(correct.shape, "computed share", have.mean().round(3))
ok = np.where(have.all(0))[0]
print("complete configs", len(ok))
