"""Batched full-batch trainer for modular-arithmetic grokking.

K independent models of identical shape (embedding + 1-hidden-layer ReLU MLP) are trained as one
tensor program (bmm).  Per-model: seed (init), split seed, lr, wd, init scale s, optional target
init norm, output multiplier.  Per-batch: p, alpha, d (embedding dim), w (hidden width),
parametrization ('std' | 'mup'), op, label mode ('true' | 'random').  Optimizer: full-batch AdamW with
decoupled decay, PyTorch convention  theta <- theta (1 - lr wd) - lr * Adam-step,  betas (0.9, 0.98).
Models are dropped from the batch once done (generalized, or fit for the 'random' labels), so results
of a model do not depend on its batch-mates (up to float summation order).
"""
import math, time, json
import numpy as np
import torch
import torch.nn.functional as F

OPS = {
    'add': lambda a, b, p: (a + b) % p,
    'sub': lambda a, b, p: (a - b) % p,
    'mul': lambda a, b, p: (a * b) % p,
    'sq': lambda a, b, p: (a * a + b * b) % p,
}
PNAMES = ['E', 'W1', 'b1', 'W2', 'b2']
GROUP = {'E': 'E', 'W1': 'W1', 'b1': 'W1', 'W2': 'W2', 'b2': 'W2'}


def split_indices(p, alpha, seed):
    n = int(round(alpha * p * p))
    perm = np.random.default_rng(seed).permutation(p * p)
    return perm[:n]


def init_model(p, d, w, seed, s=1.0, norm0=None, w_ref=None, param='std'):
    """Standard init: E ~ N(0,1); Linear U(+-1/sqrt(fan_in)) (PyTorch default).  'mup': W2 (and b2) std
    scaled by w_ref/w.  Then whole theta rescaled to ||theta||=norm0 (if given), then times s."""
    g = torch.Generator().manual_seed(int(seed))
    E = torch.randn(p, d, generator=g)
    k1 = 1 / math.sqrt(2 * d)
    W1 = (torch.rand(2 * d, w, generator=g) * 2 - 1) * k1
    b1 = (torch.rand(w, generator=g) * 2 - 1) * k1
    k2 = 1 / math.sqrt(w)
    W2 = (torch.rand(w, p, generator=g) * 2 - 1) * k2
    b2 = (torch.rand(p, generator=g) * 2 - 1) * k2
    if param == 'mup':
        r = (w_ref or w) / w
        W2, b2 = W2 * r, b2 * r
    th = dict(E=E, W1=W1, b1=b1, W2=W2, b2=b2)
    if norm0 is not None:
        n = math.sqrt(sum((v ** 2).sum().item() for v in th.values()))
        th = {k: v * (norm0 / n) for k, v in th.items()}
    return {k: v * s for k, v in th.items()}


def forward(th, A, B, gamma):
    """th: dict of (K,...) tensors; A,B: (K,n) token indices -> logits (K,n,p)."""
    K = A.shape[0]
    ar = torch.arange(K)[:, None]
    x = torch.cat([th['E'][ar, A], th['E'][ar, B]], -1)
    h = torch.relu(torch.baddbmm(th['b1'][:, None, :], x, th['W1']))
    return gamma[:, None, None] * torch.baddbmm(th['b2'][:, None, :], h, th['W2'])


def norms(th):
    sq = {k: (v ** 2).flatten(1).sum(1) for k, v in th.items()}
    nE, nW1, nW2 = sq['E'], sq['W1'] + sq['b1'], sq['W2'] + sq['b2']
    return dict(n_tot=(nE + nW1 + nW2).sqrt(), n_E=nE.sqrt(), n_W1=nW1.sqrt(), n_W2=nW2.sqrt())


def run_batch(p, alpha, d, w, specs, steps, eval_every=20, param='std', w_ref=None, op='add',
              labels='true', center=False, done_rule='gen', tau_done=0.99, hold=2, log=None, threads=None):
    """specs: list of dicts with keys seed, lr, wd, s (opt), norm0 (opt), gamma (opt), split_seed (opt).
    Returns (series dict of arrays (K,T) with NaN after a model is dropped, eval step vector, info)."""
    if threads:
        torch.set_num_threads(threads)
    K0 = len(specs)
    P2 = p * p
    allA = torch.arange(P2) // p
    allB = torch.arange(P2) % p
    ylab_all = OPS[op](allA, allB, p)
    n = int(round(alpha * P2))
    tr_idx, ths, Y = [], [], []
    for sp in specs:
        ss = sp.get('split_seed', sp['seed'])
        idx = torch.from_numpy(split_indices(p, alpha, ss))
        tr_idx.append(idx)
        if labels == 'random':
            gl = torch.Generator().manual_seed(int(sp['seed']) + 7919)
            Y.append(torch.randint(0, p, (n,), generator=gl))
        else:
            Y.append(ylab_all[idx])
        ths.append(init_model(p, d, w, sp['seed'], sp.get('s', 1.0), sp.get('norm0'), w_ref, param))
    tr_idx = torch.stack(tr_idx); Y = torch.stack(Y)
    th = {k: torch.stack([t[k] for t in ths]).contiguous().requires_grad_(True) for k in PNAMES}
    lr = torch.tensor([sp['lr'] for sp in specs], dtype=torch.float32)
    wd = torch.tensor([sp['wd'] for sp in specs], dtype=torch.float32)
    gamma = torch.tensor([sp.get('gamma', 1.0) for sp in specs], dtype=torch.float32)
    trA, trB = tr_idx // p, tr_idx % p
    mask_tr = torch.zeros(K0, P2, dtype=torch.bool)
    mask_tr.scatter_(1, tr_idx, True)
    # per-group lr / wd multipliers (mup-like: W2 lr x w_ref/w, wd x w/w_ref => lr*wd identical)
    lrm = {k: 1.0 for k in PNAMES}; wdm = {k: 1.0 for k in PNAMES}
    if param == 'mup':
        r = (w_ref or w) / w
        for k in ('W2', 'b2'):
            lrm[k] = r; wdm[k] = 1 / r
    f0 = None
    if center:
        with torch.no_grad():
            f0 = forward(th, allA[None].expand(K0, -1), allB[None].expand(K0, -1), torch.ones(K0))
    m = {k: torch.zeros_like(v) for k, v in th.items()}
    v2 = {k: torch.zeros_like(v) for k, v in th.items()}
    ids = torch.arange(K0)
    names = ['train_acc', 'test_acc', 'train_loss', 'test_loss', 'n_tot', 'n_E', 'n_W1', 'n_W2']
    T = steps // eval_every + 1
    series = {k: np.full((K0, T), np.nan, dtype=np.float32) for k in names}
    steps_v = np.arange(T) * eval_every
    streak = torch.zeros(K0, dtype=torch.long)
    b1c, b2c, eps = 0.9, 0.98, 1e-8
    t0 = time.time()
    done_at = np.full(K0, -1)

    def evaluate(ti):
        nonlocal th, m, v2, ids, lr, wd, gamma, trA, trB, Y, mask_tr, f0, tr_idx, streak
        with torch.no_grad():
            Kc = ids.shape[0]
            lg = forward(th, allA[None].expand(Kc, -1), allB[None].expand(Kc, -1), gamma)
            if center:
                lg = gamma[:, None, None] * (lg / gamma[:, None, None] - f0[ids])
            if labels == 'true':
                yall = ylab_all[None].expand(Kc, -1)
            else:  # random labels only exist on the training pairs
                yall = torch.zeros(Kc, P2, dtype=torch.long).scatter_(1, tr_idx, Y)
            ce = F.cross_entropy(lg.reshape(-1, p), yall.reshape(-1), reduction='none').view(Kc, P2)
            cor = (lg.argmax(-1) == yall).float()
            mk = mask_tr
            tr_n = mk.float().sum(1); te_n = (~mk).float().sum(1)
            res = dict(
                train_acc=(cor * mk).sum(1) / tr_n, test_acc=(cor * ~mk).sum(1) / te_n,
                train_loss=(ce * mk).sum(1) / tr_n, test_loss=(ce * ~mk).sum(1) / te_n)
            res.update(norms(th))
            for k in names:
                series[k][ids.numpy(), ti] = res[k].numpy()
            return res

    for step in range(steps + 1):
        if step % eval_every == 0:
            ti = step // eval_every
            res = evaluate(ti)
            crit = res['test_acc'] if done_rule == 'gen' else res['train_acc']
            streak = torch.where(crit >= tau_done, streak + 1, torch.zeros_like(streak))
            fin = streak >= hold
            if log and ti % max(1, 500 // eval_every) == 0:
                print(f'step {step} K={ids.shape[0]} tr={res["train_acc"].mean():.3f} te={res["test_acc"].mean():.3f} '
                      f'|th|={res["n_tot"].mean():.2f} {time.time()-t0:.0f}s', flush=True)
            if fin.any():
                done_at[ids[fin].numpy()] = step
                keep = ~fin
                if not keep.any():
                    break
                ids = ids[keep]
                th = {k: v.detach()[keep].clone().requires_grad_(True) for k, v in th.items()}
                m = {k: v[keep] for k, v in m.items()}; v2 = {k: v[keep] for k, v in v2.items()}
                lr, wd, gamma, trA, trB, Y, mask_tr, tr_idx, streak = (
                    lr[keep], wd[keep], gamma[keep], trA[keep], trB[keep], Y[keep], mask_tr[keep], tr_idx[keep], streak[keep])
        if step == steps:
            break
        # --- one full-batch AdamW step ---
        lg = forward(th, trA, trB, gamma)
        if center:
            lg = gamma[:, None, None] * (lg / gamma[:, None, None] - f0[ids][torch.arange(ids.shape[0])[:, None], tr_idx])
        loss = F.cross_entropy(lg.reshape(-1, p), Y.reshape(-1), reduction='sum') / Y.shape[1]
        grads = torch.autograd.grad(loss, [th[k] for k in PNAMES])
        t = step + 1
        bc1, bc2 = 1 - b1c ** t, 1 - b2c ** t
        with torch.no_grad():
            for k, g in zip(PNAMES, grads):
                sh = (-1,) + (1,) * (g.dim() - 1)
                m[k].mul_(b1c).add_(g, alpha=1 - b1c)
                v2[k].mul_(b2c).addcmul_(g, g, value=1 - b2c)
                lrk = (lr * lrm[k]).view(sh)
                den = (v2[k] / bc2).sqrt_().add_(eps)
                th[k].mul_(1 - lrk * (wd * wdm[k]).view(sh))
                th[k].sub_(lrk / bc1 * m[k] / den)
    info = dict(done_at=done_at.tolist(), seconds=time.time() - t0, steps=steps, eval_every=eval_every)
    return series, steps_v, info


def crossing(series_arr, steps_v, tau):
    """first eval step with value >= tau (NaN rows after drop are ignored); -1 if never."""
    ok = np.nan_to_num(series_arr, nan=-1.0) >= tau
    first = ok.argmax(1)
    return np.where(ok.any(1), steps_v[first], -1)
