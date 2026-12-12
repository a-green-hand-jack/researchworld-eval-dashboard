"""Modular addition, full-batch square MLP and matched AdamW forks."""
from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from time import perf_counter, process_time

import numpy as np
import torch as t
from torch.nn.functional import cross_entropy

ARMS = ('N', 'M', 'W', 'B0', 'BF')
READOUTS = (*ARMS, 'BF_old', 'BF_new', 'B0_old', 'B0_new', 'Sham')
METRICS = ('correct', 'margin', 'rms', 'equiv_margin', 'residual_rms')


def setup():
    t.set_num_threads(1)
    t.set_num_interop_threads(1)
    t.use_deterministic_algorithms(True)


def rng(block, prime, stream):
    # Coverage intentionally absent: nested subsets at the same prime.
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([7302991, block, prime, stream])))


def table(block, p, frac):
    pair = t.arange(p*p, dtype=t.int64)
    a, b = pair // p, pair % p
    y = (a + b) % p
    perm = rng(block, p, 0).permutation(p*p)
    n = int(p*p * frac)
    train = t.from_numpy(np.sort(perm[:n]))
    heldout = t.from_numpy(np.sort(perm[n:]))
    return a, b, y, train, heldout


def digest(*arrays):
    h = sha256()
    for a in arrays:
        a = np.asarray(a)
        h.update(f'{a.dtype.str}:{a.shape}:'.encode())
        h.update(a.tobytes())
    return h.hexdigest()


class Block(t.nn.Module):
    def __init__(self, p, width, head_width, g, pairs=False):
        super().__init__()
        w = width//2 if pairs else width
        def draw(shape, scale):
            return t.from_numpy(g.standard_normal(shape, dtype=np.float32) * scale)
        x = draw((p, w), np.float32(2**-0.5))
        y = draw((p, w), np.float32(2**-0.5))
        out = draw((w, p), np.float32(head_width**-0.5))
        if pairs:
            x, y, out = t.stack((x, x)), t.stack((y, y)), t.stack((out, -out))
        self.x, self.y, self.out = map(t.nn.Parameter, (x, y, out))
        self.pairs = pairs

    def forward(self, a, b):
        if self.pairs:
            # Pair sums are explicit in both the birth and later forwards. Two
            # independent trainable slices; no parameter tying after copying.
            h = (self.x.index_select(1, a) + self.y.index_select(1, b)).square()
            z = t.bmm(h, self.out)
            return z[0] + z[1]
        return (self.x.index_select(0, a) + self.y.index_select(0, b)).square() @ self.out


class Branch:
    def __init__(self, old, lr, wd):
        self.old = old
        self.hyper = dict(lr=lr, weight_decay=wd, betas=(.9, .999), eps=1e-8, foreach=True)
        self.opt_old = t.optim.AdamW(old.parameters(), **self.hyper)
        self.new = self.opt_new = None
        self.sham = False

    def attach(self, new, sham=False):
        assert self.new is None
        self.new = deepcopy(new)
        self.sham = sham
        if not sham:
            self.opt_new = t.optim.AdamW(self.new.parameters(), **self.hyper)

    def forward(self, a, b):
        old = self.old(a, b)
        if self.new is None or self.sham:
            return old, None, old
        new = self.new(a, b)
        return old, new, old + new

    def grad(self, a, b, y):
        self.opt_old.zero_grad(set_to_none=True)
        if self.opt_new is not None:
            self.opt_new.zero_grad(set_to_none=True)
        cross_entropy(self.forward(a, b)[2], y).backward()

    def update(self):
        self.opt_old.step()
        if self.opt_new is not None:
            self.opt_new.step()

    def step(self, a, b, y):
        self.grad(a, b, y)
        self.update()


def old_tensors(branch, gradients=False):
    result = []
    for param in branch.old.parameters():
        result.append(param.detach())
        if gradients:
            result.append(param.grad.detach())
        result.extend(v.detach() for _, v in sorted(branch.opt_old.state.get(param, {}).items()))
    return result


def maxdiff(xs, ys):
    assert len(xs) == len(ys)
    return max((x-y).abs().max().item() for x, y in zip(xs, ys, strict=True))


def mean_square(a):
    return a.square().mean().sqrt().item()


def metrics(z, labels, offset, ids, centered=None):
    z = z[ids]
    labels, offset = labels[ids], offset[ids]
    c = (z - z.mean(dim=1, keepdim=True)) if centered is None else centered[ids]
    # Correct offset is column zero with unperturbed synthetic labels.
    align = c.gather(1, offset)
    g = align.mean(dim=0)
    correct = (z.argmax(1) == labels).sum().item()
    idx = labels[:, None]
    margin = (z.gather(1, idx).squeeze(1) - z.scatter(1, idx, -t.inf).amax(1)).mean().item()
    return (correct, margin, mean_square(c), (g[0]-g[1:].max()).item(), mean_square(align-g))


def update_run_length(correct, n, streak, numerator):
    # Thresholds represented exactly: numerator = 99 (% train) or 95 (% heldout).
    return streak + 1 if 100*correct >= numerator*n else 0


def first_sustained(steps, counts, n, numerator, length=3):
    streak = 0
    for u, c in zip(steps, counts, strict=True):
        streak = update_run_length(c, n, streak, numerator)
        if streak >= length:
            return int(u)
    return None


class NumericalFailure(Exception):
    """Nonfinite scored logits, not administrative censoring."""


def run(block, config, perturb_heldout=False):
    if config.get('flush_denormal',False):
        if not t.set_flush_denormal(True):
            raise RuntimeError('this plan requires CPU flush-to-zero support')
    else:
        t.set_flush_denormal(False)
    p, narrow, middle, wide = config['prime'], *config['widths']
    H, stride = config['horizon'], config['cadence']
    lr, wd = config['lr'], config['wd']
    a,b,y,train,test = table(block, p, config['fraction'])
    train_batch = a[train], b[train], y[train]
    # Perturbation only in self-test: held-out labels cannot affect next training step.
    score_y = y.clone()
    if perturb_heldout:
        score_y[test] = (score_y[test] + 1) % p
    offset = (score_y[:, None] + t.arange(p)) % p
    split = (train, test, t.arange(p*p))
    arms, out, clocks, costs = {}, defaultdict(list), defaultdict(list), defaultdict(lambda: [0., 0.])
    statuses = {}
    checks = {'fit': None, 'fork': None, 'B0': None, 'first_step': None, 'sham': None}
    graft = Block(p, wide-narrow, wide, rng(block, p, 4), True)
    for name, w, stream in zip(('N','M','W'), (narrow,middle,wide), (1,2,3), strict=True):
        if name in config['arms']:
            arms[name] = Branch(Block(p, w, w, rng(block, p, stream)), lr, wd)
    if 'B0' in config['arms']:
        arms['B0'] = deepcopy(arms['N'])
        old = arms['B0']
        old.attach(graft)
        checks['B0'] = attachment_check(arms['N'], old, a, b, y)
    if config['sham']:
        assert 'BF' in config['arms']
    f_streak = 0
    last_sham_gap = 0.

    @contextmanager
    def meter(tag):
        s, c = perf_counter(), process_time()
        yield
        costs[tag][0] += perf_counter()-s
        costs[tag][1] += process_time()-c

    @t.no_grad()
    def score(name, u, logits):
        if not t.isfinite(logits).all().item():
            raise NumericalFailure(f'{name}: nonfinite full-table logits')
        cen = logits - logits.mean(dim=1, keepdim=True)
        out[name].append([metrics(logits, score_y, offset, m, cen) for m in split])
        clocks[name].append(u)

    for u in range(H+1):
        if u:
            if checks['fit'] is not None and u == checks['fit']+1 and 'BF' in arms:
                with meter('fork_audit'):
                    n, bf = arms['N'], arms['BF']
                    s = arms.get('Sham')
                    n.grad(*train_batch)
                    bf.grad(*train_batch)
                    if s is not None:
                        s.grad(*train_batch)
                    delta_grad = maxdiff(old_tensors(n, True), old_tensors(bf, True))
                    new_grad = {k: mean_square(v.grad) for k,v in bf.new.named_parameters()}
                    sham_grad = maxdiff(old_tensors(n, True), old_tensors(s, True)) if s else None
                    n.update()
                    bf.update()
                    if s is not None:
                        s.update()
                    delta_update = maxdiff(old_tensors(n), old_tensors(bf))
                    checks['first_step'] = dict(old_grad_maxabs=delta_grad, old_state_params_maxabs=delta_update,
                        newborn_gradient_rms=new_grad, newborn_adam_steps=[int(v['step'].item()) for v in bf.opt_new.state.values()],
                        old_adam_steps=[int(v['step'].item()) for v in bf.opt_old.state.values()],
                        sham_grad_maxabs=sham_grad,
                        sham_state_params_maxabs=maxdiff(old_tensors(n),old_tensors(s)) if s else None)
                skip = ('N','BF','Sham')
            else:
                skip = ()
            for name, arm in arms.items():
                if name not in skip and name not in statuses:
                    with meter(name):
                        arm.step(*train_batch)
        if u % stride:
            continue
        with t.no_grad():
            for name, arm in arms.items():
                if name in statuses:
                    continue
                with meter(name):
                    old, new, full = arm.forward(a, b)
                    try:
                        score(name, u, full)
                        if name in ('BF', 'B0'):
                            score(name+'_old', u, old)
                            score(name+'_new', u, new)
                        if name == 'Sham':
                            last_sham_gap = max(last_sham_gap, (full-arms['N'].old(a,b)).abs().max().item())
                    except NumericalFailure as err:
                        statuses[name] = dict(kind='numerical', update=u, reason=str(err))
            if 'N' not in statuses and checks['fit'] is None:
                f_streak = update_run_length(out['N'][-1][0][0], len(train), f_streak, 99)
                if f_streak >= 3:
                    checks['fit'] = u
                    if u < H and 'BF' in config['arms']:
                        with meter('fork_audit'):
                            bf = arms['BF'] = deepcopy(arms['N'])
                            bf.attach(graft)
                            checks['fork'] = attachment_check(arms['N'], bf, a,b,y)
                            if config['sham']:
                                s = arms['Sham'] = deepcopy(arms['N'])
                                s.attach(graft, sham=True)
                                checks['sham'] = attachment_check(arms['N'], s, a,b,y)
    if checks['sham'] is not None:
        s = arms['Sham']
        checks['sham'].update(max_full_logits_gap=last_sham_gap,
            terminal_old_state_gap=maxdiff(old_tensors(arms['N']),old_tensors(s)))
    data = {'train_ids': train.numpy(), 'holdout_ids': test.numpy()}
    for name, values in out.items():
        data[name] = np.array(values)
        data[name+'_updates'] = np.array(clocks[name], dtype=np.int32)
    receipt = dict(
        block=block, config=config, checks=checks, costs=dict(costs), statuses=statuses,
        implementation='torch square-activation AdamW', torch=t.__version__, numpy=np.__version__,
        split_sha256=digest(train,test),
        terminal_old_sha256={k:digest(*old_tensors(br)) for k,br in arms.items()},
        newborn_initial_sha256=digest(*(v.detach() for v in graft.parameters())),
    )
    return receipt, data


@t.no_grad()
def attachment_check(n, branch, a, b, y):
    z0 = n.old(a,b)
    _, newborn, z1 = branch.forward(a,b)
    return dict(old_state_params_maxabs=maxdiff(old_tensors(n),old_tensors(branch)),
        full_table_logit_maxabs=(z0-z1).abs().max().item(),
        full_table_prediction_disagreements=int((z0.argmax(1)!=z1.argmax(1)).sum().item()),
        full_table_ce_abs=abs(cross_entropy(z0,y).item()-cross_entropy(z1,y).item()),
        newborn_logit_maxabs=0. if newborn is None else newborn.abs().max().item(),
        newborn_adam_state_entries=len(branch.opt_new.state) if branch.opt_new else None)
