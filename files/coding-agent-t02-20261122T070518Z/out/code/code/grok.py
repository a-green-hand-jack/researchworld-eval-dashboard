"""Core library: synthetic modular-arithmetic data, models, one training run.

Everything is CPU / single thread friendly. One call to `run_one(cfg)` trains one model with full-batch
AdamW and returns a dict with curves and summary statistics (t_fit, t_gen, ...).
"""
import math, time, json, hashlib
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

OPS = {
    "add": lambda a, b, p: (a + b) % p,
    "sub": lambda a, b, p: (a - b) % p,
    "mul": lambda a, b, p: (a * b) % p,
    "x2y2": lambda a, b, p: (a * a + b * b) % p,
    "x3xy": lambda a, b, p: (a ** 3 + a * b) % p,
}


def cfg_key(cfg):
    return hashlib.md5(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]


def make_data(op, p, frac, split_seed, random_labels=False, label_seed=0):
    """All p^2 pairs (a,b); random train subset of size round(frac*p^2); the rest is validation.
    random_labels: replace the *training* labels by iid uniform labels (memorisation-capacity probe)."""
    a, b = np.meshgrid(np.arange(p), np.arange(p), indexing="ij")
    a, b = a.ravel(), b.ravel()
    y = OPS[op](a, b, p)
    rng = np.random.RandomState(split_seed)
    perm = rng.permutation(p * p)
    n = int(round(frac * p * p))
    tr, va = perm[:n], perm[n:]
    ytr = y[tr].copy()
    if random_labels:
        ytr = np.random.RandomState(label_seed).randint(0, p, size=n)
    t = lambda x: torch.as_tensor(x, dtype=torch.long)
    return (t(a[tr]), t(b[tr]), t(ytr)), (t(a[va]), t(b[va]), t(y[va]))


class MLP(nn.Module):
    """Shared token embedding (p x d) -> concat of the two embeddings -> ReLU hidden layer(s) -> p logits.
    Algebraically identical to nn.Linear on the concatenation; the first layer is evaluated per token
    (p x h) and then gathered, which is much cheaper on CPU."""

    def __init__(self, p, d, h, init_scale=1.0, depth=1):
        super().__init__()
        self.p, self.d, self.h, self.depth = p, d, h, depth
        self.emb = nn.Parameter(torch.randn(p, d) * init_scale)
        k1 = 1 / math.sqrt(2 * d)
        self.W1a = nn.Parameter((torch.rand(h, d) * 2 - 1) * k1 * init_scale)
        self.W1b = nn.Parameter((torch.rand(h, d) * 2 - 1) * k1 * init_scale)
        self.b1 = nn.Parameter((torch.rand(h) * 2 - 1) * k1 * init_scale)
        self.mid = nn.ModuleList()
        for _ in range(depth - 1):
            l = nn.Linear(h, h)
            with torch.no_grad():
                l.weight.mul_(init_scale); l.bias.mul_(init_scale)
            self.mid.append(l)
        self.out = nn.Linear(h, p)
        with torch.no_grad():
            self.out.weight.mul_(init_scale); self.out.bias.mul_(init_scale)

    def forward(self, a, b):
        za = self.emb @ self.W1a.T
        zb = self.emb @ self.W1b.T
        x = F.relu(za[a] + zb[b] + self.b1)
        for l in self.mid:
            x = F.relu(l(x))
        return self.out(x)


class Transformer(nn.Module):
    """One-layer decoder-style transformer on the sequence [a, b, '='], logits read at '=' (Nanda et al. style:
    no LayerNorm, no biases in attention, learned positions, ReLU MLP with d_mlp = 4 d)."""

    def __init__(self, p, d, n_heads=4, layers=1, init_scale=1.0):
        super().__init__()
        self.p, self.d, self.nh = p, d, n_heads
        s = init_scale / math.sqrt(d)
        self.tok = nn.Parameter(torch.randn(p + 1, d) * s)
        self.pos = nn.Parameter(torch.randn(3, d) * s)
        self.layers = nn.ModuleList()
        for _ in range(layers):
            self.layers.append(nn.ModuleDict(dict(
                qkv=nn.Linear(d, 3 * d, bias=False), o=nn.Linear(d, d, bias=False),
                m1=nn.Linear(d, 4 * d), m2=nn.Linear(4 * d, d))))
        self.unemb = nn.Linear(d, p, bias=False)
        with torch.no_grad():
            for L in self.layers:
                for l in L.values():
                    l.weight.mul_(init_scale)
            self.unemb.weight.mul_(init_scale)

    def forward(self, a, b):
        n = a.shape[0]
        eq = torch.full_like(a, self.p)
        x = self.tok[torch.stack([a, b, eq], 1)] + self.pos  # n,3,d
        for L in self.layers:
            q, k, v = L["qkv"](x).chunk(3, -1)
            sh = lambda t: t.view(n, 3, self.nh, self.d // self.nh).transpose(1, 2)
            att = F.scaled_dot_product_attention(sh(q), sh(k), sh(v), is_causal=True)
            x = x + L["o"](att.transpose(1, 2).reshape(n, 3, self.d))
            x = x + L["m2"](F.relu(L["m1"](x)))
        return self.unemb(x[:, 2])


def build_model(cfg):
    p = cfg["p"]
    if cfg["arch"] == "mlp":
        w = cfg["width"]
        return MLP(p, w, int(w * cfg.get("hid_mult", 1)), cfg.get("init_scale", 1.0), cfg.get("depth", 1))
    if cfg["arch"] == "tf":
        return Transformer(p, cfg["width"], cfg.get("heads", 4), cfg.get("layers", 1), cfg.get("init_scale", 1.0))
    raise ValueError(cfg["arch"])


def eval_schedule(max_steps):
    s = set(range(0, 500, 10)) | set(range(500, 5000, 50)) | set(range(5000, max_steps + 1, 100))
    return sorted(x for x in s if x <= max_steps)


@torch.no_grad()
def _evaluate(model, data):
    a, b, y = data
    lg = model(a, b)
    return (lg.argmax(-1) == y).float().mean().item(), F.cross_entropy(lg, y).item()


def summarize(steps, tr_acc, va_acc, thr=0.99):
    """t_fit: first eval step with train acc >= thr.  t_gen: first eval step from which val acc stays >= thr-0.01
    for the rest of the run (sustained).  None if never.  (known-answer tested in tests.py)"""
    steps = np.asarray(steps); tr = np.asarray(tr_acc); va = np.asarray(va_acc)
    ok_tr = np.where(tr >= thr)[0]
    t_fit = int(steps[ok_tr[0]]) if len(ok_tr) else None
    t_gen = None
    ok = va >= thr - 0.01
    if ok[-1]:
        # last index where not ok, then +1
        bad = np.where(~ok)[0]
        i = (bad[-1] + 1) if len(bad) else 0
        t_gen = int(steps[i])
    # first (unsustained) crossing of val>=thr, for robustness checks
    first = np.where(va >= thr)[0]
    t_gen_first = int(steps[first[0]]) if len(first) else None
    return dict(t_fit=t_fit, t_gen=t_gen, t_gen_first=t_gen_first)


def run_one(cfg):
    """cfg keys: arch,width,p,op,frac,split_seed,init_seed,max_steps,lr,wd,[random_labels,label_seed,init_scale,...]"""
    t0 = time.time()
    torch.set_num_threads(1)
    torch.manual_seed(cfg["init_seed"])
    train, val = make_data(cfg["op"], cfg["p"], cfg["frac"], cfg["split_seed"],
                           cfg.get("random_labels", False), cfg.get("label_seed", 0))
    model = build_model(cfg)
    nparams = sum(q.numel() for q in model.parameters())
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], betas=(0.9, 0.98), weight_decay=cfg["wd"])
    max_steps = cfg["max_steps"]
    sched = set(eval_schedule(max_steps))
    rec = dict(step=[], tr_acc=[], va_acc=[], tr_loss=[], va_loss=[], pnorm=[])
    a, b, y = train
    t_gen_seen = None
    stop_at = max_steps
    status = "budget"
    for step in range(max_steps + 1):
        if step in sched:
            ta, tl = _evaluate(model, train); va_, vl = _evaluate(model, val)
            pn = math.sqrt(sum((q.detach() ** 2).sum().item() for q in model.parameters()))
            for k, v in zip(rec, (step, ta, va_, tl, vl, pn)):
                rec[k].append(v)
            if not math.isfinite(tl):
                status = "nan"; break
            if cfg.get("early_stop", True) and va_ >= 0.99 and ta >= 0.99 and t_gen_seen is None:
                t_gen_seen = step
                stop_at = min(max_steps, step + max(500, step // 5))  # keep going to verify 'sustained'
            if cfg.get("stop_on_fit", False) and ta >= 0.99:
                status = "done"; break  # memorisation probe: only t_fit matters
            if step >= stop_at:
                status = "done"; break
        if step == max_steps:
            break
        loss = F.cross_entropy(model(a, b), y)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    out = dict(cfg=cfg, key=cfg_key(cfg), nparams=nparams, n_train=len(y), n_val=len(val[2]), status=status,
               wall=time.time() - t0, **summarize(rec["step"], rec["tr_acc"], rec["va_acc"]))
    out["final_tr_acc"], out["final_va_acc"] = rec["tr_acc"][-1], rec["va_acc"][-1]
    out["max_va_acc"] = max(rec["va_acc"])
    out["final_pnorm"] = rec["pnorm"][-1]
    out["last_step"] = rec["step"][-1]
    out["curve"] = {k: [round(x, 5) if isinstance(x, float) else x for x in v] for k, v in rec.items()}
    return out
