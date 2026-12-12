"""Build the cached item x configuration outcome matrix for one model (resumable, chunked).
usage: python run_matrix.py MODEL_DIR_NAME N_TARGET"""
import sys, os, time, numpy as np, torch
sys.path.insert(0, "/work/code")
from common import *
from scorer import Scorer
from transformers import AutoTokenizer, AutoModelForCausalLM
name, NT = sys.argv[1], int(sys.argv[2]); CH = 25
out = f"/work/cache/{name}"; os.makedirs(out, exist_ok=True)
tok = AutoTokenizer.from_pretrained("/work/models/" + name)
te, va = load(); order, L = pool_order(te, tok)
sc = Scorer(AutoModelForCausalLM.from_pretrained("/work/models/" + name, dtype=torch.float32), tok, va, quant=False)
t0 = time.time()
for c0 in range(0, NT, CH):
    f = f"{out}/chunk_{c0:05d}.npz"
    if os.path.exists(f): continue
    idx = order[c0:c0 + CH]
    lg = np.stack([sc.score_question(qblock(te.iloc[qi])) for qi in idx])        # (CH, D, S, 10)
    lg = lg.reshape(len(idx), -1, 10)                                           # config id = d*18+s
    y = te.iloc[idx].answer_index.values
    np.savez(f + ".tmp.npz", qidx=idx, y=y, logits=lg.astype(np.float16), correct=(lg.argmax(-1) == y[:, None]))
    os.rename(f + ".tmp.npz", f)
    print(f"{name} chunk {c0} done, elapsed {time.time()-t0:.0f}s", flush=True)
