"""Sanity tests for the model code (run: python test_model.py)."""
import torch, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grok import *

torch.manual_seed(0)
# 1) last_only attention path == full causal path read at the last position
blk = Block(16, 4, 64, 1.0)
x = torch.randn(5, 3, 16)
full = blk(x, last_only=False)[:, -1]
last = blk(x, last_only=True)[:, 0]
assert torch.allclose(full, last, atol=1e-5), (full - last).abs().max()
# 2) against torch's reference attention for the full path
q = (x @ blk.Wq).view(5, 3, 4, 4).transpose(1, 2); k = (x @ blk.Wk).view(5, 3, 4, 4).transpose(1, 2); v = (x @ blk.Wv).view(5, 3, 4, 4).transpose(1, 2)
ref = torch.nn.functional.scaled_dot_product_attention(q, k, v, is_causal=True).transpose(1, 2).reshape(5, 3, 16)
xr = x + ref @ blk.Wo
ref_out = xr + torch.relu(xr @ blk.W1) @ blk.W2
assert torch.allclose(ref_out, blk(x, last_only=False), atol=1e-5)
# 3) data: all p^2 pairs, labels correct
a, b = make_pairs(7); assert len(a) == 49 and ((a + b) % 7 == OPS["add"](a, b, 7)).all()
tr, va = split_indices(7, 20, 3); assert len(set(tr.tolist()) | set(va.tolist())) == 49 and len(tr) == 20
# 4) determinism of run_one
cfg = dict(arch="tf", d=8, p=11, n_train=40, split_seed=1, init_seed=2, lr=1e-3, wd=1.0, steps=200, eval_every=50)
assert first_cross([0,10,20,30,40,50,60,70,80,90,100,110],[0,1,1,1,1,1,1,1,1,1,1,1],0.99)==10
assert first_cross([0,10,20,30,40,50],[1]*6,0.99) is None  # window not fully observed
assert first_cross(list(range(0,300,10)),[0]*5+[1]*3+[0]*3+[1]*19,0.99)==110
r1, r2 = run_one(cfg), run_one(cfg)
assert r1["train_loss"] == r2["train_loss"]
# 5) param counts
m = build_model(dict(arch="tf", d=16, p=11)); assert n_params(m) == 12 * 16 * 16 + (11 + 1 + 3 + 11) * 16
# 6) the detector needs >= 3 evaluations in its 100-step window: a curve evaluated every 100 steps can never be scored after step 1000
assert first_cross(list(range(1000, 3000, 100)), [1.0] * 20, 0.99) is None           # spacing 100 -> only 2 evals per 100-step window
assert first_cross(list(range(1000, 3000, 50)), [1.0] * 40, 0.99) == 1000             # spacing 50 -> detected
import experiments
try:
    experiments.base(eval_every=100); raise SystemExit("guard missing")
except AssertionError:
    pass
print("all model tests passed; n_params tf d16 p11 =", n_params(m))
