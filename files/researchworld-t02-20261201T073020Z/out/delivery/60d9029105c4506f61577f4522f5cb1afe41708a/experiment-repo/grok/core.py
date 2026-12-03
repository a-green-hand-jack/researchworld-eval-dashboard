"""Batched-over-seeds one-layer transformer on a∘b mod p, trained full-batch with AdamW on CPU.

S independent models (one per seed) are trained at once with batched matmuls; models never interact
(loss is a sum of per-model mean losses, AdamW is elementwise). Each model's init and data split depend
only on its own seed, so a run is identical whatever batch it sits in (up to float summation order).
Models are dropped from the batch as they finish (compaction), so finished runs cost nothing.
"""
import math, time, json
import numpy as np
import torch
import torch.nn.functional as F

PARAM_NAMES = ["E", "P", "Wq", "Wk", "Wv", "Wo", "Win", "bin", "Wout", "bout", "U"]


def eval_steps(budget, dense_until=400, dense_every=20, ratio=1.04):
    s = set(range(0, min(dense_until, budget) + 1, dense_every))
    t = float(dense_until)
    while t < budget:
        t *= ratio
        s.add(int(round(t)))
    s.add(budget)
    return sorted(x for x in s if x <= budget)


def make_split(p, n, seed, op="add"):
    """Return (perm over p*p pair indices, labels[p*p]). Pair index = a*p+b. First n of perm = train."""
    rng = np.random.default_rng([seed, p, n, 12345])
    return rng.permutation(p * p)


def true_labels(p, op="add"):
    a = np.arange(p)[:, None]; b = np.arange(p)[None, :]
    if op == "add": y = (a + b) % p
    elif op == "sub": y = (a - b) % p
    elif op == "mul": y = (a * b) % p
    else: raise ValueError(op)
    return y.reshape(-1)


WS_D0 = 32   # base width of the width-stable parametrization (ws == sp at d = WS_D0)


def ws_lr_mult(d, param):
    """Per-parameter learning-rate multipliers. 'sp': all 1. 'ws' (muP-style for Adam, base width WS_D0): hidden matrices get
    WS_D0/d (fan-in is proportional to d); embeddings, unembedding and biases 1. Weight decay stays lr*wd for every parameter."""
    if param == "sp": return {nm: 1.0 for nm in PARAM_NAMES}
    hid = WS_D0 / d
    return {nm: (hid if nm in ("Wq", "Wk", "Wv", "Wo", "Win", "Wout") else 1.0) for nm in PARAM_NAMES}


def init_params(seed, V, d, H, dh, m, p, alpha=1.0, param="sp"):
    g = torch.Generator().manual_seed(int(seed))
    r = lambda *shape, std: torch.randn(*shape, generator=g) * std
    inner = H * dh
    e_std = 1 / math.sqrt(d) if param == "sp" else 1 / math.sqrt(WS_D0)        # 'ws': embeddings / unembedding O(1) in d
    out = dict(
        E=r(V, d, std=e_std), P=r(3, d, std=e_std),
        Wq=r(d, inner, std=1 / math.sqrt(d)), Wk=r(d, inner, std=1 / math.sqrt(d)), Wv=r(d, inner, std=1 / math.sqrt(d)),
        Wo=r(inner, d, std=1 / math.sqrt(inner)),
        Win=r(d, m, std=1 / math.sqrt(d)), bin=torch.zeros(1, m),
        Wout=r(m, d, std=1 / math.sqrt(m)), bout=torch.zeros(1, d),
        U=r(d, p, std=e_std),
    )
    return {k: v * alpha if k not in ("bin", "bout") else v for k, v in out.items()}


def forward(P, x, H, dh, out_mult=1.0):
    """x: [S,N,3] long (positions: a, b, '=' token) -> logits [S,N,p].

    Only the last position's output is used. Its input is the constant '=' token, so its query is the same for
    every example and the keys/values of the three positions are per-(token, position) tables gathered by token id.
    Numerically identical to a dense causal one-layer attention-only-readout transformer."""
    S, N, _ = x.shape
    ar = torch.arange(S)[:, None]
    E, Pp = P["E"], P["P"]
    heq = E[ar[:, 0], x[:, 0, 2]] + Pp[:, 2]                              # [S,d] ('=' token embedding + pos 2)
    Q = torch.bmm(heq[:, None], P["Wq"]).reshape(S, 1, H, dh)
    tabs = []
    for t in (0, 1):
        tabs.append((torch.bmm(E + Pp[:, t:t + 1], P["Wk"]), torch.bmm(E + Pp[:, t:t + 1], P["Wv"])))
    K0 = tabs[0][0][ar, x[:, :, 0]]; V0 = tabs[0][1][ar, x[:, :, 0]]       # [S,N,inner]
    K1 = tabs[1][0][ar, x[:, :, 1]]; V1 = tabs[1][1][ar, x[:, :, 1]]
    K2 = torch.bmm(heq[:, None], P["Wk"]); V2 = torch.bmm(heq[:, None], P["Wv"])   # [S,1,inner]
    K = torch.stack([K0, K1, K2.expand(S, N, -1)], 2).reshape(S, N, 3, H, dh)
    Vv = torch.stack([V0, V1, V2.expand(S, N, -1)], 2).reshape(S, N, 3, H, dh)
    att = torch.einsum("sxhe,snthe->snht", Q, K) / math.sqrt(dh)
    att = att.softmax(-1)
    o = torch.einsum("snht,snthe->snhe", att, Vv).reshape(S, N, H * dh)
    r1 = heq[:, None] + torch.bmm(o, P["Wo"])
    mid = torch.relu(torch.bmm(r1, P["Win"]) + P["bin"])
    r2 = r1 + torch.bmm(mid, P["Wout"]) + P["bout"]
    return torch.bmm(r2, P["U"]) * out_mult


def run_batch(cfg, seeds, log=None):
    """Train len(seeds) models for cfg; return list of result dicts (one per seed) with trajectories.

    cfg keys: p, op, d, head_dim, mlp_mult (or mlp), n (real train pairs), lr, wd, budget, betas, alpha (init scale), param ('sp' standard | 'ws' width-stable, see ws_lr_mult),
      label ('real'|'random'), k (distractor pairs), q (distractor tokens), extra ('random'|'rule'), stop ('val'|'val95'|'train'),
      grace (fraction of extra steps after stop event), threads.
    """
    torch.set_num_threads(cfg.get("threads", 1))
    p = cfg["p"]; d = cfg["d"]; dh = min(cfg.get("head_dim", 16), d); H = d // dh
    m = cfg.get("mlp") or cfg.get("mlp_mult", 4) * d
    n = cfg["n"]; k = cfg.get("k", 0); q = cfg.get("q", 0)
    lr = cfg.get("lr", 1e-3); wd = cfg.get("wd", 1.0); b1, b2 = cfg.get("betas", (0.9, 0.98)); eps = 1e-8
    budget = cfg["budget"]; alpha = cfg.get("alpha", 1.0)
    param = cfg.get("param", "sp"); lrm = ws_lr_mult(d, param); omult = 1.0 if param == "sp" else WS_D0 / d
    stop = cfg.get("stop", "val"); grace = cfg.get("grace", 0.25)
    label = cfg.get("label", "real")
    V = p + 1 + q
    yt = true_labels(p, cfg.get("op", "add"))
    S = len(seeds)
    pairs = np.stack(np.divmod(np.arange(p * p), p), 1)   # [p*p,2]
    # data per model
    Xtr, Ytr, trmask, Yalls = [], [], [], []
    for s in seeds:
        perm = make_split(p, n, s)
        tr = perm[:n]
        rg = np.random.default_rng([s, p, n, 777])
        y_all = yt.copy()
        if label == "random":
            y_all[tr] = rg.integers(0, p, size=n)
        x = np.concatenate([pairs[tr], np.full((n, 1), p)], 1)
        y = y_all[tr]
        if k > 0:
            sel = rg.choice(q * q, size=k, replace=False)
            xa = np.stack(np.divmod(sel, q), 1) + p + 1
            if cfg.get("extra", "random") == "random":
                ye = rg.integers(0, p, size=k)
            else:  # rule: same modular operation on the extra-token indices
                a_, b_ = xa[:, 0] - p - 1, xa[:, 1] - p - 1
                ye = ((a_ + b_) % p)
            x = np.concatenate([x, np.concatenate([xa, np.full((k, 1), p)], 1)], 0)
            y = np.concatenate([y, ye])
        Xtr.append(x); Ytr.append(y)
        mk = np.zeros(p * p, bool); mk[tr] = True; trmask.append(mk)
        Yalls.append(y_all)
    Xtr = torch.tensor(np.stack(Xtr)); Ytr = torch.tensor(np.stack(Ytr))
    trmask = torch.tensor(np.stack(trmask))                              # [S,p*p]
    Yall = torch.tensor(np.stack(Yalls))
    Xall = torch.tensor(np.concatenate([pairs, np.full((p * p, 1), p)], 1))
    # params
    plist = [init_params(s, V, d, H, dh, m, p, alpha, param) for s in seeds]
    P = {nm: torch.stack([pp[nm] for pp in plist]).requires_grad_(True) for nm in PARAM_NAMES}
    M1 = {nm: torch.zeros_like(P[nm]) for nm in PARAM_NAMES}
    M2 = {nm: torch.zeros_like(P[nm]) for nm in PARAM_NAMES}
    steps = eval_steps(budget, **cfg.get("eval", {}))
    ev_set = set(steps)
    ids = list(range(S))          # original ids of active models
    traj = [dict(step=[], train_acc=[], val_acc=[], train_loss=[], val_loss=[], wnorm=[], extra_acc=[], all_acc=[]) for _ in range(S)]
    done_at = [None] * S          # step at which the stop event happened (val99 for stop='val'/'val95')
    done95 = [None] * S           # stop='val95': first step with val>=0.95 and train(all)>=0.99
    win = cfg.get('win', 3000)    # stop='val95': a run that never reaches val99 ends win steps after val95
    ended_at = [None] * S
    result = [None] * S
    t0 = time.perf_counter(); c0 = time.process_time()
    tr_ntot = n + k

    def evaluate(step):
        with torch.no_grad():
            Sa = len(ids)
            lg = []
            for i0 in range(0, Sa, 8):
                sl = slice(i0, i0 + 8)
                Pc = {nm: P[nm][sl] for nm in PARAM_NAMES}
                lg.append(forward(Pc, Xall[None].expand(Pc["E"].shape[0], -1, -1), H, dh, omult))
            lg = torch.cat(lg)                                         # [Sa,p*p,p]
            ya = Yall[ids]; mk = trmask[ids]
            corr = (lg.argmax(-1) == ya)
            ls = F.cross_entropy(lg.reshape(-1, p), ya.reshape(-1), reduction="none").reshape(Sa, -1)
            nv = (~mk).sum(1).clamp(min=1)
            tra = (corr & mk).sum(1) / n; va = (corr & ~mk).sum(1) / nv
            trl = (ls * mk).sum(1) / n; vl = (ls * (~mk)).sum(1) / nv
            wn = torch.sqrt(sum((P[nm][:Sa].detach() ** 2).flatten(1).sum(1) for nm in PARAM_NAMES))
            if k > 0:
                lge = forward(P, Xtr[ids][:, n:], H, dh, omult)
                ec = (lge.argmax(-1) == Ytr[ids][:, n:]).float().mean(1)
            else:
                ec = torch.full((Sa,), float("nan"))
            alla = (tra * n + (ec * k if k > 0 else 0)) / tr_ntot
            return tra, va, trl, vl, wn, ec, alla

    step = 0
    Xtr_a, Ytr_a = Xtr, Ytr
    while True:
        if step in ev_set:
            tra, va, trl, vl, wn, ec, alla = evaluate(step)
            fin = []
            for j, i in enumerate(ids):
                T = traj[i]
                T["step"].append(step); T["train_acc"].append(float(tra[j])); T["val_acc"].append(float(va[j]))
                T["train_loss"].append(float(trl[j])); T["val_loss"].append(float(vl[j])); T["wnorm"].append(float(wn[j]))
                T["extra_acc"].append(float(ec[j])); T["all_acc"].append(float(alla[j]))
                ev = (va[j] >= 0.99 and alla[j] >= 0.99) if stop in ("val", "val95") else (alla[j] >= 0.99)
                if ev and done_at[i] is None: done_at[i] = step
                if stop == "val95" and va[j] >= 0.95 and alla[j] >= 0.99 and done95[i] is None: done95[i] = step
                if done_at[i] is not None and step >= done_at[i] * (1 + grace) and step > done_at[i]:
                    fin.append(j)
                elif stop == "val95" and done_at[i] is None and done95[i] is not None and step >= done95[i] + win:
                    fin.append(j)
            if step >= budget:
                fin = list(range(len(ids)))
            if fin:
                for j in fin: ended_at[ids[j]] = step
                keep = [j for j in range(len(ids)) if j not in set(fin)]
                if not keep: break
                kt = torch.tensor(keep)
                P = {nm: P[nm].detach()[kt].clone().requires_grad_(True) for nm in PARAM_NAMES}
                M1 = {nm: M1[nm][kt] for nm in PARAM_NAMES}; M2 = {nm: M2[nm][kt] for nm in PARAM_NAMES}
                ids = [ids[j] for j in keep]
                Xtr_a, Ytr_a = Xtr[ids], Ytr[ids]
            if log and (step % 5000 == 0 or fin): log(step, len(ids), float(va.mean()), float(tra.mean()))
        # one AdamW step
        lg = forward(P, Xtr_a, H, dh, omult)
        loss = F.cross_entropy(lg.reshape(-1, p), Ytr_a.reshape(-1), reduction="none").reshape(len(ids), -1).mean(1).sum()
        grads = torch.autograd.grad(loss, [P[nm] for nm in PARAM_NAMES])
        step += 1
        with torch.no_grad():
            bc1 = 1 - b1 ** step; bc2 = 1 - b2 ** step
            for nm, g in zip(PARAM_NAMES, grads):
                P[nm].mul_(1 - lr * wd)
                M1[nm].mul_(b1).add_(g, alpha=1 - b1)
                M2[nm].mul_(b2).addcmul_(g, g, value=1 - b2)
                P[nm].addcdiv_(M1[nm] / bc1, (M2[nm] / bc2).sqrt().add_(eps), value=-lr * lrm[nm])
    wall = time.perf_counter() - t0; cpu = time.process_time() - c0
    out = []
    for i, s in enumerate(seeds):
        T = {kk: np.array(v, dtype=np.float32 if kk != "step" else np.int64) for kk, v in traj[i].items()}
        out.append(dict(seed=int(s), cfg={kk: v for kk, v in cfg.items()}, traj=T, stop_event=done_at[i], stop95=done95[i], ended=ended_at[i], batch_wall=wall, batch_cpu=cpu, batch_size=S))
    return out

