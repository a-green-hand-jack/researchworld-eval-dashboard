#!/usr/bin/env python3
"""CPU training and primary checkpoint measurements for modular addition."""
import argparse
import json
import math
import os
import platform
import time
import traceback
from pathlib import Path

import numpy as np
from scipy.linalg import solve
import torch
from torch import nn
from torch.nn import functional as F


SEED_SALTS = dict(split=101, permutation=211, core_features=307, core_head=401,
                  extra_features=503, extra_head=601)
STRATA = ('train', 'held', 'held_transpose_seen', 'held_transpose_unseen')
BRANCHES = ('full', 'core', 'extra')
PROBE_STEPS = (0, 50, 100, 250, 500, 1000, 2000, 4000, 6000, 8000, 10000, 12000,
               16000, 20000, 24000)
PROBE_LAMBDA = 1e-4


def rng(block, stream):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([block, SEED_SALTS[stream]])))


def data(p, pct, block, permuted):
    a, b = np.indices((p, p)).reshape(2, -1)
    y = (a + b) % p
    tr = np.sort(rng(block, 'split').permutation(p*p)[:p*p*pct//100])
    seen = np.zeros(p*p, dtype=bool)
    seen[tr] = True
    ht = np.flatnonzero(~seen)
    ts = seen[b*p+a]
    ys = y[tr]
    yt = ys[rng(block, 'permutation').permutation(len(tr))] if permuted else ys
    return a, b, y, yt, (tr, ht, np.flatnonzero(~seen & ts), np.flatnonzero(~seen & ~ts))


class Bank(nn.Module):
    def __init__(self, p, width, block, prefix, freeze, gain=1.):
        super().__init__()
        self.freeze = freeze
        self.scale = gain / math.sqrt(width)
        self.u = nn.Parameter(torch.from_numpy((0.60*rng(block, prefix+'_features')
                                               .standard_normal((width, 2*p))).astype('float32')),
                              requires_grad=not freeze)
        self.v = nn.Parameter(torch.from_numpy((0.10*rng(block, prefix+'_head')
                                               .standard_normal((width, p))).astype('float32')))

    def features(self, a, b):
        p = self.v.shape[1]
        # Two independent positional lookup tables; no bias or imposed symmetry.
        return (self.u[:, a] + self.u[:, b+p]).T.contiguous().square()

    def forward(self, a, b, cached=None):
        h = self.features(a, b) if cached is None else cached
        return (h @ self.v) * self.scale


def one_hot(y, p):
    return np.eye(p, dtype=np.float64)[y]


def ridge_from_features(h, targets, train, lam=PROBE_LAMBDA):
    """Centered, train-only ridge with intercept on h/sqrt(width)."""
    h = h.astype(np.float64, copy=True) / np.sqrt(h.shape[1])
    h -= h[train].mean(0)
    z = h[train]
    ym = targets.mean(0)
    yc = targets - ym
    penalty = len(train)*lam
    if len(train) >= h.shape[1]:
        gram = z.T@z
        gram.flat[::gram.shape[0]+1] += penalty
        return h @ solve(gram, z.T@yc, assume_a='pos') + ym
    gram = z@z.T
    gram.flat[::gram.shape[0]+1] += penalty
    return (h@z.T) @ solve(gram, yc, assume_a='pos') + ym


def kernel_reference(a, b, target, train):
    da = (a[:, None] == a[train]).astype(np.float64)
    db = (b[:, None] == b[train]).astype(np.float64)
    k = 0.60**4 * (4 + 2*(da+db)**2)
    rm = k.mean(1, keepdims=True)
    cm = k[train].mean(0)
    k = k - rm - cm + cm.mean()
    gram = k[train].copy()
    gram.flat[::len(train)+1] += PROBE_LAMBDA * len(train)
    ym = target.mean(0)
    return k @ solve(gram, target-ym, assume_a='pos') + ym


def structure(h, p):
    h = h.astype(np.float64).reshape(p, p, -1)
    j = h - h.mean(0) - h.mean(1, keepdims=True) + h.mean((0, 1))
    # Each of the p cyclic classes contains p cells.
    aligned = np.array([j[np.arange(p), (c-np.arange(p))%p].mean(0) for c in range(p)])
    return np.array([np.square(j).sum(), p*np.square(aligned).sum()])


def loss_rows(logits, y, loss):
    if loss == 'ce':
        return F.cross_entropy(logits, y, reduction='none')
    return (0.5*(logits - F.one_hot(y, logits.shape[1])).square().sum(-1))


def load_json(path):
    return json.loads(Path(path).read_text())


def atomic_json(path, obj):
    tmp = path.with_suffix('.writing')
    tmp.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False)+'\n')
    tmp.replace(path)


def atomic_npz(path, arrays):
    tmp = path.with_suffix('.writing.npz')
    np.savez_compressed(tmp, **arrays)
    tmp.replace(path)


def train_case(args, spec, arm, block):
    p, pct = spec['p'], spec['pct']
    cadence = spec['cadence']
    horizon = spec['horizon'] if args.horizon is None else args.horizon
    assert horizon % cadence == 0
    loss = arm.get('loss', spec['loss'])
    opt_name = arm.get('optimizer', spec['optimizer'])
    lr = arm.get('lr', spec['lr'])
    wd = arm.get('wd', spec['wd'])
    run_path = Path(args.output) / f"{spec['regime']}__{arm['id']}__{block:06d}"
    run_path.mkdir(parents=True, exist_ok=True)
    status, trace, resume_file = (run_path/name for name in ('status.json', 'trace.npz', 'resume.pt'))
    source_spec = dict(spec)
    del source_spec['arms'], source_spec['blocks']
    config = dict(spec=source_spec, arm=arm, block=block, rng='NumPy SeedSequence([block,salt])/PCG64',
                  rng_salts=SEED_SALTS, loss=loss, optimizer=opt_name, lr=lr, wd=wd,
                  torch_version=str(torch.__version__), numpy_version=np.__version__,
                  python_version=platform.python_version(), float='float32', threads=1)
    if status.exists():
        prior_status = load_json(status)
        if config != prior_status['config']:
            raise ValueError(f'cannot overwrite a run with different configuration: {run_path}')
        old_h = prior_status['last_checkpoint']
        if prior_status['status']=='complete' and old_h >= horizon:
            return
    else:
        prior_status = {}
    started = time.perf_counter()
    a0, b0, y0, yt0, ids0 = data(p, pct, block, arm.get('permute', False))
    na = tuple(map(len, ids0))
    a, b, y, yt = (torch.from_numpy(arr) for arr in (a0,b0,y0,yt0))
    ids = tuple(torch.from_numpy(ix) for ix in ids0)
    train = ids[0]
    y_with_permutation = y.clone()
    y_with_permutation[train] = yt
    train_target = one_hot(yt0, p)
    target_t = F.one_hot(yt,p)
    at, bt = a[train], b[train]
    banks = {}
    for prefix in ('core', 'extra'):
        width = arm.get(prefix, 0)
        if width:
            freeze = prefix == 'extra' and arm.get('freeze', False)
            gain = arm.get('gain', 1.) if prefix == 'core' else 1.
            banks[prefix] = Bank(p, width, block, prefix, freeze, gain)
    modules = nn.ModuleDict(banks)
    pars = [parm for parm in modules.parameters() if parm.requires_grad]
    if opt_name == 'adamw':
        opt = torch.optim.AdamW(pars, lr=lr, weight_decay=wd, foreach=False, fused=False)
    elif opt_name == 'sgd':
        if wd:
            raise ValueError('decay for SGD not configured')
        opt = torch.optim.SGD(pars, lr=lr, foreach=False, fused=False)
    else:
        raise ValueError(opt_name)
    frozen = {key: bank.features(a,b) for key,bank in banks.items() if bank.freeze}
    frozen_train = {key: h[train] for key,h in frozen.items()}
    columns = ('step','correct','loss_sum','train_residual_sq_sum','grad_norm','prev_update_norm',
               'probe_correct','structure_energy','parameter_norm')
    rows = {k: [] for k in columns}
    init_audit = np.full((2,4), np.nan)
    baseline = dict(kernel_correct=np.full(4,-1, dtype=np.int64), rank=-1,
                    condition=np.nan, ridge_correct=np.full(4,-1,dtype=np.int64))
    prev_update = np.full((2,2), np.nan)
    elapsed_prior = 0.
    begin = 0
    if resume_file.exists() and trace.exists():
        saved = torch.load(resume_file, weights_only=False)
        begin, elapsed_prior = saved['step'], saved['elapsed']
        with np.load(trace) as n:
            for k in columns:
                rows[k] = list(n[k])
            if rows['step'][-1] != begin:
                raise RuntimeError(f'inconsistent checkpoint and trace at {run_path}')
            init_audit = n['init_audit']
            baseline = {key:n[key] for key in baseline}
            prev_update = n['prev_update_norm'][-1]
        modules.load_state_dict(saved['model'])
        opt.load_state_dict(saved['optimizer'])
    last_good = (int(rows['step'][-1]) if rows['step'] else -1)
    failed = None

    def preds_correct(logits):
        pred = logits.argmax(-1)
        return [int((pred[ix]==y_with_permutation[ix]).sum()) for ix in ids]

    try:
        for t in range(begin, horizon+1):
            measuring = (t%cadence == 0)
            if t > begin and measuring:
                prev_update = np.full((2,2), np.nan)
                for j,key in enumerate(('core','extra')):
                    if key in banks:
                        for k,(param, prev) in enumerate(zip((banks[key].u,banks[key].v), old[key])):
                            prev_update[j,k] = float(torch.linalg.vector_norm(param.detach()-prev))
            opt.zero_grad(set_to_none=True)
            tl = [bank(at,bt,frozen_train.get(key)) for key,bank in banks.items()]
            logits = tl[0] if len(tl)==1 else tl[0]+tl[1]
            objective = loss_rows(logits,yt,loss).mean()
            objective.backward()
            if measuring and not (t==begin and last_good==begin):
                with torch.no_grad():
                    if not torch.isfinite(objective):
                        raise FloatingPointError(f'non-finite objective at step {t}')
                    h = {key: frozen[key] if key in frozen else bank.features(a,b) for key,bank in banks.items()}
                    l = {key:(h[key]@bank.v)*bank.scale for key,bank in banks.items()}
                    l['full'] = list(l.values())[0] if len(l)==1 else l['core']+l['extra']
                    correct = np.full((3,4),-1,dtype=np.int64)
                    loss_sum = np.full((3,4),np.nan)
                    for j,key in enumerate(BRANCHES):
                        if key not in l:
                            continue
                        if not torch.isfinite(l[key]).all():
                            raise FloatingPointError(f'non-finite logits at step {t}, bank {key}')
                        correct[j] = preds_correct(l[key])
                        r = loss_rows(l[key], y_with_permutation, loss)
                        loss_sum[j] = [float(r[ix].sum(dtype=torch.float64)) for ix in ids]
                    resid = (logits.softmax(1) if loss == 'ce' else logits)-target_t
                    resid_sum = float(resid.detach().square().sum(dtype=torch.float64))
                    grad = np.full((2,2),np.nan)
                    paramnorm = np.full((2,2),np.nan)
                    probes = np.full((2,4),-1,dtype=np.int64)
                    energy = np.full((2,2),np.nan)
                    for j,key in enumerate(('core','extra')):
                        if key not in banks:
                            continue
                        bank = banks[key]
                        for k,param in enumerate((bank.u,bank.v)):
                            paramnorm[j,k] = param.norm().item()
                            if param.grad is not None:
                                grad[j,k] = param.grad.norm().item()
                        if t in PROBE_STEPS:
                            h_np = h[key].numpy()
                            energy[j] = structure(h_np,p)
                            # The static frozen probe was computed at t=0; do not resolve it.
                            if key not in frozen or t==0:
                                probes[j] = preds_correct(torch.from_numpy(ridge_from_features(h_np,train_target,ids0[0])))
                            else:
                                probes[j] = rows['probe_correct'][0][j]
                        if t==0:
                            init_audit[j] = [h[key].square().mean().sqrt().item(),
                                             (h[key]-h[key].mean(0)).square().mean().sqrt().item(),
                                             l[key].square().mean().sqrt().item(),
                                             (l[key]-l[key].mean(0)).square().mean().sqrt().item()]
                    if t==0 and arm.get('reference',False):
                        hf = h['extra'].numpy()[ids0[0]].astype(np.float64)
                        sv = np.linalg.svd(hf, compute_uv=False)
                        baseline['rank'] = int(np.sum(sv > max(hf.shape)*np.finfo(sv.dtype).eps*sv[0]))
                        baseline['condition'] = float(sv[0]/sv[-1])
                        baseline['ridge_correct'] = probes[1]
                        baseline['kernel_correct'] = preds_correct(torch.from_numpy(kernel_reference(a0,b0,train_target,ids0[0])))
                    for k,v in zip(columns,(t,correct,loss_sum,resid_sum,grad,prev_update,probes,energy,paramnorm)):
                        rows[k].append(v)
                    last_good = t
            if t < horizon:
                if (t+1)%cadence == 0:
                    old = {k:(m.u.detach().clone(),m.v.detach().clone()) for k,m in banks.items()}
                opt.step()
    except Exception as e:
        failed = f'{type(e).__name__}: {e}'
        (run_path/'error.txt').write_text(traceback.format_exc())
    elapsed = elapsed_prior + time.perf_counter() - started
    if rows['step']:
        atomic_npz(trace, {**{k:np.asarray(v) for k,v in rows.items()}, 'n':np.asarray(na),
                           'init_audit':init_audit, 'train_idx':ids0[0], 'train_targets':yt0,
                           **baseline})
    if not failed and not args.no_state:
        tmp = resume_file.with_suffix('.writing')
        torch.save(dict(step=horizon,elapsed=elapsed,model=modules.state_dict(),optimizer=opt.state_dict()), tmp)
        os.replace(tmp, resume_file)
    atomic_json(status, dict(config=config, status='failed' if failed else 'complete', error=failed,
          last_checkpoint=last_good, horizon_requested=horizon, n=list(na), seconds=elapsed,
          params_total=sum(parm.numel() for parm in modules.parameters()),
          params_trainable=sum(parm.numel() for parm in pars)))
    print(f'{run_path.name}: {"FAILED "+failed if failed else last_good} in {elapsed:.2f}s', flush=True)
    if failed:
        raise RuntimeError(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--regime', action='append')
    parser.add_argument('--arm', action='append')
    parser.add_argument('--block', action='append', type=int)
    parser.add_argument('--horizon', type=int)
    parser.add_argument('--shard', default='0/1', help='0-based index / shard count')
    parser.add_argument('--no-state', action='store_true', help='omit resumable optimizer state')
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    i,n = map(int,args.shard.split('/'))
    assert 0 <= i < n
    plan = load_json(args.config)
    error = False
    jobs = [(spec,arm,block) for s in plan['regimes']
            if args.regime is None or s['regime'] in args.regime
            for spec in [{**plan['defaults'],**s}] for block in spec['blocks']
            if args.block is None or block in args.block for arm in spec['arms']
            if args.arm is None or arm['id'] in args.arm]
    if not jobs:
        parser.error('no cases match the selection')
    for spec,arm,block in jobs[i::n]:
        try:
            train_case(args,spec,arm,block)
        except Exception:
            traceback.print_exc()
            error = True
    raise SystemExit(int(error))


if __name__ == '__main__':
    main()
