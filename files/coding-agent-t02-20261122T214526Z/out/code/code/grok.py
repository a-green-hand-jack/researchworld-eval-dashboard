"""Core library: modular-arithmetic data, small models, one training run.

Everything is CPU / single-thread so that many runs can be packed on the cores.
`run_one(cfg)` is deterministic given cfg (split seed and init seed are explicit).
"""
import math
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

CODE_REV = "grok-v2"

OPS = {
    "add": lambda a, b, p: (a + b) % p,
    "sub": lambda a, b, p: (a - b) % p,
    "mul": lambda a, b, p: (a * b) % p,
    "quad": lambda a, b, p: (a * a + a * b + b * b) % p,
}


def make_pairs(p):
    a = torch.arange(p).repeat_interleave(p)
    b = torch.arange(p).repeat(p)
    return a, b


def split_indices(p, n_train, split_seed):
    rng = np.random.RandomState(split_seed)
    perm = rng.permutation(p * p)
    return torch.from_numpy(perm[:n_train]), torch.from_numpy(perm[n_train:])


# ----------------------------------------------------------------------------------------
# Models
# ----------------------------------------------------------------------------------------
class Block(nn.Module):
    def __init__(self, d, n_heads, d_mlp, init_scale):
        super().__init__()
        self.h, self.dh = n_heads, d // n_heads
        s = init_scale
        self.Wq = nn.Parameter(torch.randn(d, d) * s / math.sqrt(d))
        self.Wk = nn.Parameter(torch.randn(d, d) * s / math.sqrt(d))
        self.Wv = nn.Parameter(torch.randn(d, d) * s / math.sqrt(d))
        self.Wo = nn.Parameter(torch.randn(d, d) * s / math.sqrt(d))
        self.W1 = nn.Parameter(torch.randn(d, d_mlp) * s / math.sqrt(d))
        self.W2 = nn.Parameter(torch.randn(d_mlp, d) * s / math.sqrt(d_mlp))

    def forward(self, x, last_only):
        # x: (B, T, d). If last_only, only the final position is produced (all that is read out).
        # Softmax is written out by hand: torch's fused softmax is very slow for the tiny
        # (B, h, 1, 3) tensors of this task on CPU.
        B, T, d = x.shape
        k = (x @ self.Wk).view(B, T, self.h, self.dh)
        v = (x @ self.Wv).view(B, T, self.h, self.dh)
        if last_only:
            q = (x[:, -1] @ self.Wq).view(B, 1, self.h, self.dh)
            sc = (q * k).sum(-1) / math.sqrt(self.dh)  # (B, T, h)
            e = torch.exp(sc - sc.max(1, keepdim=True).values)
            att = e / e.sum(1, keepdim=True)
            o = (att.unsqueeze(-1) * v).sum(1).reshape(B, 1, d)
            x = x[:, -1:] + o @ self.Wo
        else:
            q = (x @ self.Wq).view(B, T, self.h, self.dh).permute(0, 2, 1, 3)
            sc = (q @ k.permute(0, 2, 3, 1)) / math.sqrt(self.dh)  # (B, h, T, T)
            sc = sc.masked_fill(~torch.ones(T, T, dtype=torch.bool).tril(), float("-inf"))
            e = torch.exp(sc - sc.max(-1, keepdim=True).values)
            att = e / e.sum(-1, keepdim=True)
            o = (att @ v.permute(0, 2, 1, 3)).permute(0, 2, 1, 3).reshape(B, T, d)
            x = x + o @ self.Wo
        return x + torch.relu(x @ self.W1) @ self.W2


class Transformer(nn.Module):
    """Nanda-style transformer: tokens [a, b, '='], no LayerNorm, no biases, ReLU MLP,
    untied unembedding, read out at '='. d_mlp = mlp_mult * d."""

    def __init__(self, p, d, n_layers=1, n_heads=None, mlp_mult=4, init_scale=1.0):
        super().__init__()
        n_heads = n_heads if n_heads else min(4, max(1, d // 8))
        self.E = nn.Parameter(torch.randn(p + 1, d) * init_scale / math.sqrt(d))
        self.P = nn.Parameter(torch.randn(3, d) * init_scale / math.sqrt(d))
        self.blocks = nn.ModuleList([Block(d, n_heads, mlp_mult * d, init_scale) for _ in range(n_layers)])
        self.U = nn.Parameter(torch.randn(d, p) * init_scale / math.sqrt(d))
        self.p = p

    def forward(self, a, b):
        eq = torch.full_like(a, self.p)
        x = self.E[torch.stack([a, b, eq], 1)] + self.P
        L = len(self.blocks)
        for i, blk in enumerate(self.blocks):
            x = blk(x, last_only=(i == L - 1))
        return x[:, -1] @ self.U


class MLP(nn.Module):
    """Embedding + MLP: [E[a] ; E[b]] -> (width -> width)^(n_layers-1) -> width -> p. Size knob = width."""

    def __init__(self, p, d, n_layers=1, init_scale=1.0):
        super().__init__()
        s = init_scale
        self.E = nn.Parameter(torch.randn(p, d) * s / math.sqrt(d))
        dims = [2 * d] + [d] * n_layers
        self.W = nn.ParameterList([nn.Parameter(torch.randn(i, o) * s / math.sqrt(i)) for i, o in zip(dims[:-1], dims[1:])])
        self.U = nn.Parameter(torch.randn(d, p) * s / math.sqrt(d))

    def forward(self, a, b):
        x = torch.cat([self.E[a], self.E[b]], -1)
        for W in self.W:
            x = torch.relu(x @ W)
        return x @ self.U


def build_model(cfg):
    if cfg["arch"] == "tf":
        return Transformer(cfg["p"], cfg["d"], cfg.get("layers", 1), cfg.get("heads", None), cfg.get("mlp_mult", 4), cfg.get("init_scale", 1.0))
    if cfg["arch"] == "mlp":
        return MLP(cfg["p"], cfg["d"], cfg.get("layers", 1), cfg.get("init_scale", 1.0))
    raise ValueError(cfg["arch"])


def n_params(model):
    return sum(x.numel() for x in model.parameters())


@torch.no_grad()
def evaluate(model, a, b, y, chunk=8192):
    tot_loss, tot_correct = 0.0, 0
    for i in range(0, len(a), chunk):
        lg = model(a[i:i + chunk], b[i:i + chunk])
        tot_loss += F.cross_entropy(lg, y[i:i + chunk], reduction="sum").item()
        tot_correct += (lg.argmax(-1) == y[i:i + chunk]).sum().item()
    n = len(a)
    return tot_loss / n, tot_correct / n


def first_cross(steps, accs, thr, window=100, min_evals=3):
    """First eval step s such that every eval in [s, s+window] has acc >= thr (at least `min_evals`
    evals, and the window must be fully observed). None if never."""
    n = len(steps)
    for i in range(n):
        if accs[i] < thr:
            continue
        j = i
        while j + 1 < n and steps[j + 1] <= steps[i] + window:
            j += 1
        if steps[j] < steps[i] + window or j - i + 1 < min_evals:
            continue
        if all(a >= thr for a in accs[i:j + 1]):
            return steps[i]
    return None


def run_one(cfg):
    """cfg keys: arch, d, p, op, n_train, split_seed, init_seed, lr, wd, steps, eval_every,
    [layers, heads, mlp_mult, init_scale, labels ('true'|'random'), thr, stop_on ('both' default | 'train'), fine_until, beta2]
    Returns a result dict (curves + summary)."""
    torch.set_num_threads(1)
    p = cfg["p"]
    a_all, b_all = make_pairs(p)
    y_all = OPS[cfg.get("op", "add")](a_all, b_all, p)
    tr, va = split_indices(p, cfg["n_train"], cfg["split_seed"])
    if cfg.get("labels", "true") == "random":
        g = np.random.RandomState(cfg["split_seed"] + 7919)
        y_all = torch.from_numpy(g.randint(0, p, size=p * p))
    atr, btr, ytr = a_all[tr], b_all[tr], y_all[tr]
    ava, bva, yva = a_all[va], b_all[va], y_all[va]

    torch.manual_seed(cfg["init_seed"])
    model = build_model(cfg)
    N = n_params(model)
    opt = torch.optim.AdamW(model.parameters(), lr=cfg["lr"], weight_decay=cfg["wd"], betas=(0.9, cfg.get("beta2", 0.98)))
    thr = cfg.get("thr", 0.99)
    ev = cfg["eval_every"]
    steps, trl, tra, val_l, val_a, pn = [], [], [], [], [], []
    t0 = time.time()
    n_va = len(ava)
    for step in range(cfg["steps"] + 1):
        if step % ev == 0 or (step < cfg.get("fine_until", 1000) and step % 10 == 0):
            l1, a1 = evaluate(model, atr, btr, ytr)
            l2, a2 = evaluate(model, ava, bva, yva) if n_va > 0 else (float("nan"), float("nan"))
            steps.append(step); trl.append(l1); tra.append(a1); val_l.append(l2); val_a.append(a2)
            pn.append(math.sqrt(sum((q.detach() ** 2).sum().item() for q in model.parameters())))
            if not math.isfinite(l1):
                break
            if cfg.get("stop_on") == "train":
                if first_cross(steps, tra, thr) is not None:
                    break
            elif n_va > 0 and first_cross(steps, val_a, thr) is not None and first_cross(steps, tra, thr) is not None:
                break
        if step == cfg["steps"]:
            break
        loss = F.cross_entropy(model(atr, btr), ytr)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    out = dict(cfg=cfg, n_params=N, rev=CODE_REV, wall=time.time() - t0, last_step=steps[-1],
               steps=steps, train_loss=trl, train_acc=tra, val_loss=val_l, val_acc=val_a, pnorm=pn)
    T_train = first_cross(steps, tra, thr)
    T_val = first_cross(steps, val_a, thr) if n_va > 0 else None
    out.update(T_train=T_train, T_val=T_val, final_train_acc=tra[-1], final_val_acc=val_a[-1], max_val_acc=max(val_a))
    return out
