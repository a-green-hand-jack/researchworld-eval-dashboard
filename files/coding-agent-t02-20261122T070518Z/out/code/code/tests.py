"""Known-answer and null tests. Run: python tests.py  (prints PASS/FAIL, exit code != 0 on failure)."""
import sys, numpy as np, torch
sys.path.insert(0, "/work/code")
from grok import summarize, make_data, build_model, OPS, MLP, Transformer, run_one

ok = True
def check(name, cond, info=""):
    global ok
    ok &= bool(cond); print(("PASS" if cond else "FAIL"), name, info)

# 1. summarize(): synthetic curves with known answers
steps = np.arange(0, 1000, 10)
tr = np.where(steps >= 100, 1.0, 0.2); va = np.where(steps >= 600, 1.0, 0.01)
r = summarize(steps, tr, va); check("summarize known t_fit/t_gen", r["t_fit"] == 100 and r["t_gen"] == 600, r)
va2 = va.copy(); va2[-5:] = 0.5          # val collapses at the end -> not sustained
r = summarize(steps, tr, va2); check("summarize unsustained val -> t_gen None, t_gen_first set", r["t_gen"] is None and r["t_gen_first"] == 600, r)
r = summarize(steps, np.full_like(tr, .5), va); check("never fit -> t_fit None", r["t_fit"] is None)
va3 = np.where(steps >= 50, 1.0, 0.0); tr3 = np.where(steps >= 300, 1.0, 0.0)
r = summarize(steps, tr3, va3); check("generalise before fit allowed (G<0)", r["t_gen"] == 50 and r["t_fit"] == 300, r)

# 2. data: labels equal the operation; train/val disjoint and exhaustive; random-label null
for op in OPS:
    (a, b, y), (a2, b2, y2) = make_data(op, 31, 0.4, 3)
    check(f"labels correct ({op})", bool((y == OPS[op](a, b, 31)).all() and (y2 == OPS[op](a2, b2, 31)).all()))
(a, b, y), (a2, b2, y2) = make_data("add", 31, 0.4, 3)
ids = set((a * 31 + b).tolist()) & set((a2 * 31 + b2).tolist())
check("train/val disjoint, sizes sum to p^2", len(ids) == 0 and len(y) + len(y2) == 31 * 31)
(_, _, yr), _ = make_data("add", 31, 0.4, 3, random_labels=True, label_seed=3)
check("random labels are not the true labels (agreement ~ 1/p)", abs((yr == y).float().mean().item() - 1 / 31) < 0.03)

# 3. MLP gather trick == plain concat-linear formulation
torch.manual_seed(0)
m = MLP(13, 8, 16)
a = torch.randint(0, 13, (50,)); b = torch.randint(0, 13, (50,))
x = torch.cat([m.emb[a], m.emb[b]], 1) @ torch.cat([m.W1a, m.W1b], 1).T + m.b1
ref = m.out(torch.relu(x))
check("MLP gather == concat-linear", torch.allclose(ref, m(a, b), atol=1e-5))

# 4. null: a model trained on random labels must not generalise (val acc ~ 1/p); and the metric agrees
r = run_one(dict(arch="mlp", p=23, op="add", frac=0.5, split_seed=0, init_seed=0, max_steps=1500, lr=1e-3, wd=0.0,
                 width=64, random_labels=True, early_stop=False))
check("random-label null: final val acc < 3/p, memorised train acc high", r["final_va_acc"] < 3 / 23 and r["final_tr_acc"] > 0.9,
      (r["final_tr_acc"], r["final_va_acc"], r["t_gen"]))
# 5. sanity: true labels, small p, generalises
r = run_one(dict(arch="mlp", p=23, op="add", frac=0.6, split_seed=0, init_seed=0, max_steps=12000, lr=1e-3, wd=1.0, width=64))
check("true-label p=23 add: val acc rises far above random-label null (1/p=0.043)", r["max_va_acc"] > 0.12, (r["t_fit"], r["max_va_acc"]))
# 6. transformer builds, runs, same seed -> same result (determinism)
c = dict(arch="tf", p=23, op="add", frac=0.5, split_seed=0, init_seed=1, max_steps=60, lr=1e-3, wd=1.0, width=32)
r1, r2 = run_one(c), run_one(c)
check("determinism (tf)", r1["curve"]["tr_loss"] == r2["curve"]["tr_loss"])
sys.exit(0 if ok else 1)
