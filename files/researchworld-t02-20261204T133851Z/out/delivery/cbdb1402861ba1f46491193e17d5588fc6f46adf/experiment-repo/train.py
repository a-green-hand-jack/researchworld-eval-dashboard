#!/usr/bin/env python3
"""Full-batch modular-addition experiments; no external data.

All trainable matrices are float32. Explicit gradients/AdamW make the
intervention on effective weights visible; checks.py compares against autograd
and torch.optim.AdamW. RNGs are PCG64 via NumPy, independently derived by domain.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

BETA1, BETA2, EPS = .9, .98, 1e-8
NAMESPACE = {"pilot": 82208387, "confirmation": 210177311}


def seed(namespace, block, stream, p=0, width=0):
    # A distinct seed per split/init/permutation domain, not Python hash().
    return int(np.random.SeedSequence([NAMESPACE[namespace], block, stream, p, width])
               .generate_state(1, dtype=np.uint64)[0])


def rng(s):
    return np.random.Generator(np.random.PCG64(s))


def digest(a):
    return hashlib.sha256(np.asarray(a).tobytes(order='C')).hexdigest()


def problem(p, split_seed, perm_seed=None):
    idx = np.arange(p*p, dtype=np.int64)
    rev = idx % p * p + idx // p
    sel = np.zeros(len(idx), dtype=bool)
    sel[rng(split_seed).permutation(len(idx))[:len(idx)//2]] = True
    train_ids, held_ids = idx[sel], idx[~sel]
    unseen = ~sel[rev[held_ids]]

    def data(ids, perm):
        a, b = ids // p, ids % p
        y = (a+b) % p
        if perm is not None:
            y = rng(perm).permutation(y)
        return tuple(torch.from_numpy(v) for v in (a, b, y))

    return (data(train_ids, perm_seed), data(held_ids, None),
            torch.from_numpy(unseen), train_ids, held_ids)


def initial(p, m, init_seed):
    gen = rng(init_seed)
    sizes = [math.sqrt(.5), math.sqrt(.5), 1 / math.sqrt(m)]
    return [torch.from_numpy(gen.standard_normal((p, m), dtype=np.float32)).mul_(s)
            for s in sizes]


def forward(theta, a, b):
    u, v, w = theta
    z = u[a] + v[b]
    h = z.square()
    return z, h, F.linear(h, w)


def gradients(theta, data, freeze=False):
    a, b, y = data
    z, h, logits = forward(theta, a, b)
    # Gradient of mean cross-entropy, each ordered training pair weighted equally.
    dlogits = logits.softmax(dim=1)
    dlogits[torch.arange(y.numel()), y] -= 1
    dlogits.div_(y.numel())
    dw = dlogits.T @ h
    if freeze:
        return [None, None, dw]
    dz = (dlogits @ theta[2]).mul_(z).mul_(2.)
    du = torch.zeros_like(theta[0]).index_add_(0, a, dz)
    dv = torch.zeros_like(theta[1]).index_add_(0, b, dz)
    return [du, dv, dw]


def rms(x):
    return float(x.square().mean().sqrt())


def update(theta, m1, m2, grads, step, lr, wd, scale, measure=False):
    size = None
    bc1, sbc2 = 1 - BETA1**step, math.sqrt(1 - BETA2**step)
    for i, (q, a, b, g) in enumerate(zip(theta, m1, m2, grads)):
        if g is None:  # Freeze both the gradient update and the explicit decay.
            continue
        q.mul_(1 - lr * wd)
        a.lerp_(g, 1 - BETA1)
        b.mul_(BETA2).addcmul_(g, g, value=1 - BETA2)
        denom = b.sqrt().div_(sbc2).add_(EPS)
        alpha = lr / bc1 * (scale if i == 2 else 1.)
        q.addcdiv_(a, denom, value=-alpha)
        if i == 2 and measure:
            size = alpha * rms(a / denom)  # Not net parameter change.
    return size


def scores(logits, y, reverse_unseen=None):
    correct = logits.argmax(dim=1).eq(y)
    losses = F.cross_entropy(logits, y, reduction='none')
    n_correct = int(correct.sum())
    n = y.numel()
    out = (n_correct, n, float(losses.mean()))
    if reverse_unseen is None:
        return out
    n_rev = int(reverse_unseen.sum())
    return out + (int(correct[reverse_unseen].sum()), n_rev,
                  float(losses[reverse_unseen].mean()) if n_rev else None)


def assess(theta, orig, train, held, unseen, step, shuffle):
    tr = scores(forward(theta, *train[:2])[2], train[2])
    hh = (None,)*6 if shuffle else scores(forward(theta, *held[:2])[2], held[2], unseen)
    row = dict(zip(('fit_correct','fit_n','fit_loss','held_correct','held_n','held_loss',
                    'unseen_correct','unseen_n','unseen_loss'), tr+hh))
    for name, q, q0 in zip(('u','v','w'), theta, orig):
        row[f'{name}_rms'] = rms(q)
        row[f'{name}_displacement'] = rms(q-q0)
    if not all(x is None or math.isfinite(x) for x in row.values()):
        raise FloatingPointError(f'nonfinite eval at update {step}')
    return dict(step=step, **row)


def atomic_json(path, data):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    os.replace(tmp, path)


def save_state(path, theta, m1, m2, step):
    tmp = path.with_suffix('.tmp')
    torch.save(dict(theta=theta, m1=m1, m2=m2, step=step), tmp)
    os.replace(tmp, path)


def load_state(path):
    d = torch.load(path, weights_only=True, map_location='cpu')
    return d['theta'], d['m1'], d['m2'], d['step']


def train_run(spec, target, checkpoint=None, fork_state=None):
    """Train independently, resume from the exact H boundary, or fork at fit confirmation.

    A fork's row at t_fork evaluates the unmodified inherited model. Parent and
    fork both use global Adam bias correction. For continuation, concatenate
    parent trace with resumed rows strictly after the resume boundary.
    """
    target = Path(target)
    target.mkdir(parents=True, exist_ok=False)
    t_wall, t_cpu = time.perf_counter(), time.process_time()
    p, width, horizon, cad = (spec[k] for k in ('p','width','horizon','cadence'))
    assert horizon % cad == 0 and horizon >= cad
    lr, wd = spec['lr'], spec['decay']
    scale = math.sqrt(64 / width) if spec['policy'] == 'scaled' else 1.
    shuffle = spec.get('shuffle', False)
    bench = spec.get('benchmark', False)
    freeze = fork_state is not None
    if checkpoint and freeze:
        raise ValueError('cannot resume and fork at once')
    ss = seed(spec['namespace'], spec['block'], 0, p)
    si = seed(spec['namespace'], spec['block'], 1, p, width)
    sp = seed(spec['namespace'], spec['block'], 2, p) if shuffle else None
    train, held, unseen, train_ids, held_ids = problem(p, ss, sp)
    orig = initial(p, width, si)
    if checkpoint or freeze:
        theta, m1, m2, start = load_state(checkpoint or fork_state)
        assert start % cad == 0 and horizon > start
    else:
        theta = [q.clone() for q in orig]
        m1 = [torch.zeros_like(q) for q in theta]
        m2 = [torch.zeros_like(q) for q in theta]
        start = 0
    meta = dict(spec, scale=scale, split_seed=ss, init_seed=si, perm_seed=sp,
                train_n=len(train_ids), held_n=len(held_ids), reverse_unseen_n=int(unseen.sum()),
                train_ids_sha256=digest(train_ids), train_labels_sha256=digest(train[2]),
                init_sha256=[digest(q) for q in orig],
                init_logits_sha256=digest(forward(orig, *train[:2])[2]),
                params=3*p*width, start=start, freeze=freeze,
                resumed=bool(checkpoint), decay_contraction=1-lr*wd,
                adaptive_step_definition='RMS(-lr * scale * bias_corrected_m / (sqrt(bias_corrected_v) + eps))',
                init_w_rms=rms(orig[2]), torch=str(torch.__version__), numpy=np.__version__,
                arch_platform=os.uname().machine, threads=torch.get_num_threads())
    atomic_json(target/'spec.json', meta)
    fit_n = held_n = 0  # lengths of current runs of evaluations above threshold
    fit_confirm = held_confirm = None
    eval_start = (not bench and not checkpoint)
    if eval_start:
        row = assess(theta, orig, train, held, unseen, start, shuffle)
    col = list(row) if eval_start else ['step','fit_correct','fit_n','fit_loss','held_correct','held_n','held_loss',
                                        'unseen_correct','unseen_n','unseen_loss','u_rms','u_displacement',
                                        'v_rms','v_displacement','w_rms','w_displacement']
    with (target/'trace.csv').open('w', newline='') as trace, (target/'adaptive.csv').open('w', newline='') as diagnostic:
        writer = csv.DictWriter(trace, col)
        writer.writeheader()
        adapt = csv.writer(diagnostic)
        adapt.writerow(('step','w_adaptive_rms','w_adaptive_relative'))
        if eval_start:
            writer.writerow(row)
            fit_n = int(100*row['fit_correct'] >= 99*row['fit_n'])
            held_n = int(not shuffle and 100*row['held_correct'] >= 95*row['held_n'])
        for t in range(start+1, horizon+1):
            g = gradients(theta, train, freeze=freeze)
            size = update(theta, m1, m2, g, t, lr, wd, scale, measure=t<=20)
            if size is not None and not bench:
                adapt.writerow((t, size, size/meta['init_w_rms']))
            if not bench and t % cad == 0:
                row = assess(theta, orig, train, held, unseen, t, shuffle)
                writer.writerow(row)
                fit_n = fit_n+1 if 100*row['fit_correct'] >= 99*row['fit_n'] else 0
                held_n = held_n+1 if not shuffle and 100*row['held_correct'] >= 95*row['held_n'] else 0
                if held_n >= 3 and held_confirm is None:
                    held_confirm = t
                if fit_n >= 3 and fit_confirm is None:
                    fit_confirm = t
                    if spec.get('capture_fork', False) and held_confirm is None and t < horizon:
                        save_state(target/'fork.pt', theta, m1, m2, t)
    if spec.get('save_horizon', False):
        save_state(target/'horizon.pt', theta, m1, m2, horizon)
    elapsed = dict(wall_seconds=time.perf_counter()-t_wall, cpu_seconds=time.process_time()-t_cpu,
                   updates=horizon-start, observed_fit_confirmation=fit_confirm,
                   observed_held_confirmation=held_confirm)
    atomic_json(target/'complete.json', elapsed)
    return elapsed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('spec', type=Path, help='single run JSON configuration')
    parser.add_argument('target', type=Path)
    parser.add_argument('--checkpoint', type=Path)
    parser.add_argument('--fork-state', type=Path)
    args = parser.parse_args()
    torch.set_num_threads(1)
    print(train_run(json.loads(args.spec.read_text()), args.target, args.checkpoint, args.fork_state))


if __name__ == '__main__':
    main()
