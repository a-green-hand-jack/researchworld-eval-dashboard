"""Train a full-batch quadratic lookup MLP; one atomic trace per configuration."""
import os
os.environ.update(OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
import argparse
import hashlib
import json
from pathlib import Path
import time
import resource
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

torch.set_num_threads(1)
torch.set_num_interop_threads(1)

class Net(nn.Module):
    def __init__(self, p, width, seed):
        super().__init__()
        # Init independent of the split and of the training-label intervention.
        rng = torch.Generator().manual_seed(seed + 100_000)
        self.left = nn.Parameter(torch.randn(p, width, generator=rng) * .5)
        self.right = nn.Parameter(torch.randn(p, width, generator=rng) * .5)
        self.out = nn.Parameter(torch.randn(width, p, generator=rng) / width**.5)

    def forward(self, a, b):
        return (self.left[a] + self.right[b]).square() @ self.out


def make_data(p, fraction, seed, labels, policy='ordered'):
    a = torch.arange(p).repeat_interleave(p)
    b = torch.arange(p).repeat(p)
    y = (a+b) % p
    rng = torch.Generator().manual_seed(seed)
    n = int(fraction*p*p)
    if policy == 'ordered':
        train, test = torch.randperm(p*p, generator=rng).split([n, p*p-n])
    elif policy == 'grouped':
        diagonals = torch.arange(p) * (p+1)
        left, right = torch.triu_indices(p,p,offset=1)
        pairs = torch.stack((p*left+right,p*right+left),dim=1)
        nd = min((i for i in range(p+1) if (n-i)%2==0 and 0<=n-i<=pairs.numel()),
                 key=lambda i:(abs(i-fraction*p),i))
        no = (n-nd)//2
        dt, dv = diagonals[torch.randperm(p,generator=rng)].split([nd,p-nd])
        ot, ov = pairs[torch.randperm(len(pairs),generator=rng)].split([no,len(pairs)-no])
        def join(d,o):
            ids = torch.cat((d,o.flatten()))
            return ids[torch.randperm(len(ids),generator=rng)]
        train, test = join(dt,ot), join(dv,ov)
        assert len(train)==n and len(test)==p*p-n
        assert torch.equal(torch.cat((train,test)).sort().values, torch.arange(p*p))
        assert not torch.isin((train%p)*p + train//p,test).any()
    else:
        raise ValueError(policy)
    train_y = y[train].clone()
    if labels == 'shuffle':
        train_y = train_y[torch.randperm(len(train), generator=torch.Generator().manual_seed(seed+200_000))]
    return a, b, y, train, test, train_y


def run(cfg, path):
    start, cpu = time.perf_counter(), time.process_time()
    a, b, y, train, test, train_y = make_data(cfg['p'], cfg['fraction'], cfg['seed'], cfg['labels'],
                                             cfg.get('split_policy','ordered'))
    model = Net(cfg['p'], cfg['width'], cfg['seed'])
    if cfg.get('features') == 'frozen':
        model.left.requires_grad_(False)
        model.right.requires_grad_(False)
    opt = torch.optim.AdamW((t for t in model.parameters() if t.requires_grad), lr=cfg['lr'],
                            weight_decay=cfg['decay'], foreach=False, fused=False)
    a_train, b_train = a[train], b[train]
    rows = []
    for step in range(cfg['steps']+1):
        if step % cfg['every'] == 0 or step == cfg['steps']:
            with torch.no_grad():
                logits = model(a,b)
                pred = logits.argmax(dim=1)
                rows.append([step, int((pred[train] == train_y).sum()), int((pred[test] == y[test]).sum()),
                             F.cross_entropy(logits[train], train_y).item(), F.cross_entropy(logits[test],y[test]).item(),
                             sum(t.square().sum().item() for t in model.parameters())])
                if not np.isfinite(rows[-1]).all():
                    raise ValueError(f'non-finite metrics at step {step}')
        if step == cfg['steps']:
            break
        opt.zero_grad(set_to_none=True)
        F.cross_entropy(model(a_train,b_train),train_y).backward()
        opt.step()
    result = dict(config=cfg, n_train=len(train), n_test=len(test), n_params=sum(t.numel() for t in model.parameters()),
                  n_trainable=sum(t.numel() for t in model.parameters() if t.requires_grad),
                  split_sha256=hashlib.sha256(train.numpy().astype('<i8').tobytes()).hexdigest(),
                  train_y_sha256=hashlib.sha256(train_y.numpy().astype('<i8').tobytes()).hexdigest(),
                  columns=['step','train_correct','holdout_correct','train_ce','holdout_ce','param_sqnorm'],
                  history=rows, elapsed_s=time.perf_counter()-start, cpu_s=time.process_time()-cpu,
                  rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(f'.{os.getpid()}.tmp')
    temp.write_text(json.dumps(result, separators=(',',':'), allow_nan=False)+'\n')
    temp.replace(path)
    return result


def path_for(out, cfg):
    key = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]
    return out / f"p{cfg['p']}_w{cfg['width']}_d{cfg['decay']:g}_{cfg['labels']}_s{cfg['seed']}_{key}.json"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--width', type=int, required=True)
    p.add_argument('--seed', type=int, required=True)
    p.add_argument('--decay', type=float, required=True)
    p.add_argument('--p', type=int, default=23)
    p.add_argument('--fraction', type=float, default=.4)
    p.add_argument('--lr', type=float, default=.01)
    p.add_argument('--steps', type=int, default=2500)
    p.add_argument('--every', type=int, default=25)
    p.add_argument('--labels', choices=['rule','shuffle'], default='rule')
    args = vars(p.parse_args()); out = args.pop('out')
    path = path_for(out, args)
    if path.exists():
        assert json.loads(path.read_text())['config'] == args
        print('exists', path, flush=True)
        return
    result = run(args, path)
    print(path, f"{result['elapsed_s']:.2f}s", flush=True)

if __name__ == '__main__':
    main()
