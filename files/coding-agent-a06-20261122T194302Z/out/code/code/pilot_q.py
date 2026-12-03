import sys, time, numpy as np, torch
sys.path.insert(0, "/work/code")
from common import *
from scorer import Scorer
from transformers import AutoTokenizer, AutoModelForCausalLM
name = sys.argv[1]; n = int(sys.argv[2]); modes = sys.argv[3].split(",")
tok = AutoTokenizer.from_pretrained("/work/models/" + name)
te, va = load(); order, L = pool_order(te, tok)
R = {}
for mode in modes:
    sc = Scorer(AutoModelForCausalLM.from_pretrained("/work/models/" + name, dtype=torch.float32), tok, va, quant=(mode == "q"))
    t = time.time(); R[mode] = np.stack([sc.score_question(qblock(te.iloc[qi])) for qi in order[:n]]); el = time.time() - t
    y = te.iloc[order[:n]].answer_index.values
    acc = (R[mode].argmax(-1) == y[:, None, None])
    print(name, mode, "sec/q", el / n, "acc", acc.mean(), "config-acc sd", acc.mean(0).std(), flush=True)
if len(modes) == 2:
    print("argmax agreement fp32 vs q8", (R["f"].argmax(-1) == R["q"].argmax(-1)).mean())
