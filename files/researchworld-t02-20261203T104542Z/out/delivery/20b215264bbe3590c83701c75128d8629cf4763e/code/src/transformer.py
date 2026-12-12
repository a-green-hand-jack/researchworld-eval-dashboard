"""One-layer transformer (Nanda et al. 2023 style: tokens a, b, '='; learned positions; 4 heads; ReLU MLP; no LayerNorm,
no biases; prediction from the '=' position) trained full-batch with torch.optim.AdamW (decoupled decay, betas .9/.98).
Standard init: nn.Embedding N(0,1) (token + position), nn.Linear default U(+-1/sqrt(fan_in)).  Same npz/series format as
grok.run_batch for K=1, so summarize.py applies (n_params in meta).  Usage: python src/transformer.py cells.json OUTDIR [--only a,b]
cell: {"name","p","alpha","d","heads","d_mlp","lr","wd","seed","steps","eval_every","s"(init scale), "emb_std"(multiplier of the N(0,1) embedding draw, default 1)}"""
import sys, os, json, time, math, argparse
import numpy as np, torch, torch.nn as nn, torch.nn.functional as F
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grok


class Block(nn.Module):
    def __init__(s, d, heads, d_mlp):
        super().__init__()
        s.h, s.dh = heads, d // heads
        s.qkv = nn.Linear(d, 3 * d, bias=False); s.o = nn.Linear(d, d, bias=False)
        s.m1 = nn.Linear(d, d_mlp, bias=False); s.m2 = nn.Linear(d_mlp, d, bias=False)

    def forward(s, x):
        B, T, D = x.shape
        q, k, v = s.qkv(x).view(B, T, 3, s.h, s.dh).permute(2, 0, 3, 1, 4)
        att = F.scaled_dot_product_attention(q, k, v, is_causal=False)  # all 3 positions attend to all (as Nanda)
        x = x + s.o(att.transpose(1, 2).reshape(B, T, D))
        return x + s.m2(torch.relu(s.m1(x)))


class TinyTransformer(nn.Module):
    def __init__(s, p, d, heads, d_mlp):
        super().__init__()
        s.tok = nn.Embedding(p + 1, d); s.pos = nn.Embedding(3, d)
        s.blk = Block(d, heads, d_mlp); s.un = nn.Linear(d, p, bias=False); s.p = p

    def forward(s, a, b):
        eq = torch.full_like(a, s.p)
        x = s.tok(torch.stack([a, b, eq], 1)) + s.pos.weight[None]
        return s.un(s.blk(x)[:, 2])


def run_cell(c, outdir, log=True):
    torch.set_num_threads(1)
    p, alpha, seed = c['p'], c['alpha'], c['seed']
    torch.manual_seed(seed)
    model = TinyTransformer(p, c['d'], c['heads'], c['d_mlp'])
    if c.get('emb_std', 1.0) != 1.0:      # Nanda et al. initialise token/position embeddings as N(0, 1/d): emb_std = d**-0.5 rescales the N(0,1) draw
        with torch.no_grad():
            model.tok.weight.mul_(c['emb_std']); model.pos.weight.mul_(c['emb_std'])
    if c.get('s', 1.0) != 1.0:
        with torch.no_grad():
            for q in model.parameters():
                q.mul_(c['s'])
    npar = sum(q.numel() for q in model.parameters())
    idx = torch.from_numpy(grok.split_indices(p, alpha, seed))
    allA, allB = torch.arange(p * p) // p, torch.arange(p * p) % p
    y_all = grok.OPS[c.get('op', 'add')](allA, allB, p)
    mask = torch.zeros(p * p, dtype=torch.bool); mask[idx] = True
    opt = torch.optim.AdamW(model.parameters(), lr=c['lr'], betas=(0.9, 0.98), weight_decay=c['wd'], eps=1e-8)
    ev, steps = c['eval_every'], c['steps']
    names = ['train_acc', 'test_acc', 'train_loss', 'test_loss', 'n_tot', 'n_E', 'n_W1', 'n_W2']
    T = steps // ev + 1
    ser = {k: np.full((1, T), np.nan, np.float32) for k in names}
    streak, done, t0 = 0, -1, time.time()
    for step in range(steps + 1):
        if step % ev == 0:
            with torch.no_grad():
                lg = model(allA, allB)
                ce = F.cross_entropy(lg, y_all, reduction='none'); cor = (lg.argmax(-1) == y_all).float()
                tr_n, te_n = mask.sum(), (~mask).sum()
                emb = (model.tok.weight ** 2).sum() + (model.pos.weight ** 2).sum()
                att = sum((getattr(model.blk, n).weight ** 2).sum() for n in ('qkv', 'o'))
                mlp = sum((getattr(model.blk, n).weight ** 2).sum() for n in ('m1', 'm2')) + (model.un.weight ** 2).sum()
                vals = [(cor * mask).sum() / tr_n, (cor * ~mask).sum() / te_n, (ce * mask).sum() / tr_n, (ce * ~mask).sum() / te_n,
                        (emb + att + mlp).sqrt(), emb.sqrt(), att.sqrt(), mlp.sqrt()]  # n_W1 = attention, n_W2 = MLP + unembed
                for k, v in zip(names, vals):
                    ser[k][0, step // ev] = float(v)
            streak = streak + 1 if ser['test_acc'][0, step // ev] >= 0.99 else 0
            if log and (step // ev) % 10 == 0:
                print(f"{c['name']} step {step} tr={ser['train_acc'][0, step // ev]:.3f} te={ser['test_acc'][0, step // ev]:.3f} "
                      f"|th|={ser['n_tot'][0, step // ev]:.1f} {time.time() - t0:.0f}s", flush=True)
            if streak >= 2:
                done = step; break
        if step == steps:
            break
        opt.zero_grad()
        F.cross_entropy(model(allA[idx], allB[idx]), y_all[idx]).backward()
        opt.step()
    meta = dict(name=c['name'], p=p, alpha=alpha, d=c['d'], w=c['d_mlp'], param='std', op=c.get('op', 'add'), labels='true', center=False,
                steps=steps, eval_every=ev, arch='transformer', heads=c['heads'], n_params_override=npar, torch=torch.__version__,
                specs=[dict(seed=seed, lr=c['lr'], wd=c['wd'], s=c.get('s', 1.0))], info=dict(done_at=[done], seconds=time.time() - t0))
    np.savez_compressed(os.path.join(outdir, c['name'] + '.npz'), steps=np.arange(T) * ev, meta=json.dumps(meta), **ser)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cells'); ap.add_argument('outdir')
    ap.add_argument('--only', default=''); ap.add_argument('--skip-existing', action='store_true')
    a = ap.parse_args(); os.makedirs(a.outdir, exist_ok=True)
    only = set(filter(None, a.only.split(',')))
    for c in json.load(open(a.cells)):
        if (only and c['name'] not in only) or (a.skip_existing and os.path.exists(os.path.join(a.outdir, c['name'] + '.npz'))):
            continue
        run_cell(c, a.outdir); print('DONE', c['name'], flush=True)
