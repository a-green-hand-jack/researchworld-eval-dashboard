"""Assemble the cached logits blocks into the correctness matrix.
  python assemble_matrix.py --dir /hutian/work/matrix_q3_06b --out matrix_q3_06b.npz [--allow_partial]
Questions are ordered O (2000) then W (2000) as in score_matrix.py; YO [2000, M], YW [2000, M] are 0/1 correctness
(argmax over letters == answer_index). Configs with missing blocks are dropped (listed) unless all are present."""
import argparse, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rwe.menu import build_pools, build_menu

ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--parquet", default="/hutian/work/data/mmlu-pro/data/test-00000-of-00001.parquet")
ap.add_argument("--lengths", default="/hutian/work/pool_lengths.csv"); ap.add_argument("--block", type=int, default=250)
ap.add_argument("--allow_partial", action="store_true")
a = ap.parse_args()
df, pools = build_pools(a.parquet, a.lengths)
menu = build_menu()
order = np.concatenate([pools["O"], pools["W"]])
ans = df.answer_index.values[order]
nopt = np.array([len(df.options[i]) for i in order])
nomask = np.arange(10)[None, :] >= nopt[:, None]       # letters beyond the number of options are never valid answers
nb = len(order) // a.block
Y, have, LG = [], [], []
for c in range(len(menu)):
    fs = [f"{a.dir}/c{c:03d}_b{b:02d}.npy" for b in range(nb)]
    if not all(os.path.exists(f) for f in fs):
        continue
    L = np.concatenate([np.load(f) for f in fs])
    L[nomask] = -np.inf
    LG.append(L.astype(np.float16))
    Y.append((L.argmax(1) == ans).astype(np.uint8)); have.append(c)
if not have:
    sys.exit("no complete config")
Y = np.stack(Y, 1)
nO = len(pools["O"])
LG = np.stack(LG, 1)     # [N, M, 10] letter logits (float16), for the evaluation-noise factor
np.savez_compressed(a.out, YO=Y[:nO], YW=Y[nO:], LO=LG[:nO], LW=LG[nO:], gold_O=ans[:nO], gold_W=ans[nO:], cfg_ids=np.array(have), bank_W=np.flatnonzero(np.isin(pools["W"], pools["P"])), questions_O=pools["O"], questions_W=pools["W"])
missing = [c for c in range(len(menu)) if c not in have]
print(f"{len(have)} configs assembled; missing {missing}")
print("accuracy per config (O):", np.round(Y[:nO].mean(0), 3).tolist())
