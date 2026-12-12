"""CPU training and trajectory export for the modular two-clock study."""
import copy
import hashlib
import time
from dataclasses import dataclass

import numpy as np
import torch
from torch import nn
from torch.nn import functional as nnf

CADENCE = 10
NCONF = 3
STRATA = ('reverse_seen', 'reverse_unseen', 'diagonal')
# Separate streams keyed by named split/initialization block, not Python's hash.
STREAMS = {'split': 11, 'init': 13, 'shuffle': 17, 'added': 19}


def rng(block, stream):
    return np.random.default_rng(np.random.SeedSequence([20261205, int(block), STREAMS[stream]]))


def make_data(p, n, block, topology='ordered', shuffled=False):
    gen = rng(block, 'split')
    if topology == 'ordered':
        train = np.sort(gen.choice(p*p, n, replace=False))
    elif topology == 'grouped':
        a, b = np.triu_indices(p, 1)
        choices = [d for d in range(p+1) if (n-d) % 2 == 0 and 0 <= (n-d)//2 <= len(a)]
        d = min(choices, key=lambda d: (abs(d*p-n), d))
        singles = gen.choice(p, d, replace=False)
        pair_idx = gen.choice(len(a), (n-d)//2, replace=False)
        i, j = a[pair_idx], b[pair_idx]
        train = np.sort(np.concatenate(((p+1)*singles, p*i+j, p*j+i)))
    else:
        raise ValueError(topology)
    ids = np.arange(p*p)
    a, b = ids//p, ids%p
    is_train = np.isin(ids, train)
    held = ids[~is_train]
    rev = is_train[p*b+a]
    diagonal = a == b
    strata = (held[(~diagonal & rev)[held]], held[(~diagonal & ~rev)[held]], held[diagonal[held]])
    assert len(train) == n and sum(map(len, strata)) == len(held)
    assert topology != 'grouped' or not len(strata[0])
    x = torch.zeros((p*p, 2*p), dtype=torch.float32)
    x[ids, a] = x[ids, p+b] = 1.
    y = (a+b) % p
    yfit = rng(block, 'shuffle').permutation(y[train]) if shuffled else y[train]
    digest = hashlib.sha256(train.astype('<i8').tobytes()).hexdigest()
    return (x, torch.from_numpy(y), torch.from_numpy(yfit), train, held, strata, digest)


class SquareBlock(nn.Module):
    def __init__(self, p, width, gen, added=False):
        super().__init__()
        # Per-unit draws prefix-coupled across native widths: input lookup and readout base draws.
        base = gen.standard_normal((width, 3*p), dtype=np.float32)
        self.inp = nn.Parameter(torch.from_numpy(np.ascontiguousarray(.4*base[:, :2*p])))
        out = np.zeros((p, width), dtype='float32') if added else np.ascontiguousarray((.5/width**.5)*base[:, 2*p:].T)
        self.out = nn.Parameter(torch.from_numpy(out))

    def forward(self, x):
        return nnf.linear(nnf.linear(x, self.inp).square(), self.out)


class SquareNet(nn.Module):
    def __init__(self, p, width, block):
        super().__init__()
        self.base = SquareBlock(p, width, rng(block, 'init'))
        self.bias = nn.Parameter(torch.zeros(p))
        self.added = None

    def base_logits(self, x):
        return self.base(x) + self.bias

    def forward(self, x):
        base = self.base_logits(x)
        return base if self.added is None else base + self.added(x)


def new_fit(p, width, block, lr, wd):
    model = SquareNet(p, width, block)
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd, betas=(.9, .999), eps=1e-8,
                            foreach=False, fused=False)
    return model, opt


@torch.no_grad()
def add_block(model, opt, x, p, extra, block):
    before = model(x)
    model.added = SquareBlock(p, extra, rng(block, 'added'), added=True)
    opt.add_param_group({'params': model.added.parameters()})
    after = model(x)
    assert torch.isfinite(before).all() and torch.equal(before, after), 'insertion changed logits'
    assert all(param not in opt.state for param in model.added.parameters())
    return float((after-before).abs().max())


@dataclass
class Clock:
    consecutive: int = 0
    time: int | None = None

    def observe(self, update, qualifies):
        self.consecutive = self.consecutive+1 if qualifies else 0
        if self.time is None and self.consecutive >= NCONF:
            self.time = int(update)
        return self.time


def threshold(correct, denom, pct):
    # Exact integer tie handling (e.g. 99% of 480 requires 476 correct).
    return correct * 100 >= pct * denom


METRICS = ('t', 'train_correct', 'held_correct', 'train_loss', 'held_loss',
           *(f'{s}_correct' for s in STRATA), *(f'{s}_loss' for s in STRATA),
           'held_margin', 'logit_ratio', 'inp_move', 'out_norm', 'abl_train_loss', 'abl_held_loss')
METRIC_INDEX = {name: i for i, name in enumerate(METRICS)}


def score(model, data, t, init_inputs, fit_only):
    x, y, yfit, train, held, strata, _ = data
    with torch.no_grad():
        if fit_only:
            z = model(x[train])
            if not z.isfinite().all():
                return None
            fit = nnf.cross_entropy(z, yfit)
            if not fit.isfinite():
                return None
            return [t, int((z.argmax(1) == yfit).sum()), None, float(fit), *([None]*(len(METRICS)-4))]
        zbase = model.base_logits(x)
        added = model.added(x) if init_inputs is not None else None
        z = zbase if added is None else zbase + added
        if not z.isfinite().all():
            return None
        yy = y.clone()
        yy[train] = yfit
        correct = z.argmax(1) == yy
        loss = nnf.cross_entropy(z, yy, reduction='none')
        margin = z.gather(1, yy[:, None]).squeeze(1) - z.scatter(1, yy[:, None], float('-inf')).max(1).values
        if not loss.isfinite().all() or not margin.isfinite().all():
            return None
        stat = [t, int(correct[train].sum()), int(correct[held].sum()), float(loss[train].mean()), float(loss[held].mean()),
                *(int(correct[s].sum()) for s in strata), *(float(loss[s].mean()) if len(s) else None for s in strata),
                float(margin[held].mean())]
        if added is None:
            stat.extend([None]*5)
        else:
            def norm(z):
                h = z[held].double()
                return float((h-h.mean(1, keepdim=True)).norm())
            abl = nnf.cross_entropy(zbase, yy, reduction='none')
            z_norm = norm(z)
            stat.extend([norm(added)/z_norm if z_norm else None, float((model.added.inp-init_inputs).double().norm()),
                         float(model.added.out.double().norm()), float(abl[train].mean()), float(abl[held].mean())])
        return stat


def train_path(model, opt, data, budget, *, fit_only=False, fresh_window=False, save_gate=False):
    assert budget % CADENCE == 0
    wall, cpu = time.perf_counter(), time.process_time()
    x, _, yfit, train, held, strata, digest = data
    xfit = x[train].contiguous()
    init_inputs = None if model.added is None else model.added.inp.detach().clone()
    rows, fail, gate = [], None, None
    fit, gen = Clock(), Clock()
    for t in range(budget+1):
        if t % CADENCE == 0:
            rec = score(model, data, t, init_inputs, fit_only)
            if rec is None:
                fail = t
                break
            rows.append(rec)
            if not fresh_window or t > 0:
                new = fit.time is None
                ftime = fit.observe(t, threshold(rec[1], len(train), 99))
                gtime = None if fit_only else gen.observe(t, threshold(rec[2], len(held), 95))
                if save_gate and new and ftime is not None and gtime is None:
                    gate = copy.deepcopy((model, opt))
        if t < budget:
            opt.zero_grad(set_to_none=True)
            loss = nnf.cross_entropy(model(xfit), yfit)
            loss.backward()
            opt.step()
    return {'rows': rows, 'first_nonfinite_evaluation': fail,
            'last_valid_update': rows[-1][0] if rows else None,
            'train_n': len(train), 'held_n': len(held), 'strata_n': dict(zip(STRATA, map(len, strata))),
            'split_sha256': digest, 'actual_budget': budget, 'fit_event': fit.time, 'held_event': gen.time,
            'model_parameters': sum(v.numel() for v in model.parameters()),
            'wall_seconds': time.perf_counter()-wall, 'cpu_seconds': time.process_time()-cpu}, gate


def same_prefix(narrow, sham):
    offset = narrow['fit_event']//CADENCE
    old = narrow['rows'][offset:offset+len(sham['rows'])]
    new = sham['rows'][:len(old)]
    assert len(old) >= 1
    # Values independent of the local time axis. No tolerance needed on same process/runtime.
    assert all(a[1:] == b[1:] for a, b in zip(old, new)), 'sham failed to reproduce narrow continuation'
    return len(old)


def run_block(spec, block, mode):
    p, n = spec['p'], spec['train_n']
    H, lr, wd, w0, w1 = (spec[k] for k in ('H', 'lr', 'weight_decay', 'narrow', 'wide'))
    data = make_data(p, n, block, 'grouped' if mode == 'grouped' else 'ordered')
    arms = {}
    out = {'block': block, 'mode': mode, 'spec': spec, 'arms': arms}

    def native(width, *, budget=H, fit_only=False, gate=False, dat=data, decay=wd):
        model, opt = new_fit(p, width, block, lr, decay)
        return train_path(model, opt, dat, budget, fit_only=fit_only, save_gate=gate)

    def branches(narrow, gate):
        if gate is None:
            out['gate_status'] = ('prefix_failure' if narrow['fit_event'] is None and narrow['first_nonfinite_evaluation'] is not None
                                  else 'no_fit' if narrow['fit_event'] is None else 'held_by_fit')
            return
        out['gate_status'] = 'eligible'
        out['gate_update'] = narrow['fit_event']
        out['gate_held_accuracy'] = narrow['rows'][narrow['fit_event']//CADENCE][2]/narrow['held_n']
        m, o = gate
        added_m, added_o = copy.deepcopy((m, o))
        errors = {'late': add_block(added_m, added_o, data[0], p, w1-w0, block)}
        arms['late_sham'], _ = train_path(m, o, data, H, fresh_window=True)
        out['sham_matched_checkpoints'] = same_prefix(narrow, arms['late_sham'])
        arms['late_add'], _ = train_path(added_m, added_o, data, H, fresh_window=True)
        out.update({f'{k}_insertion_max_abs': v for k, v in errors.items()})

    if mode == 'ref':
        arms['native_128'], _ = native(128)
    elif mode in ('primary', 'extension', 'grouped', 'zero', 'altprime'):
        widths = spec['grid_widths'] if mode == 'primary' else [w0, w1]
        for w in widths:
            arms[f'native_{w}'], _ = native(w, budget=2*H if mode == 'extension' else H, decay=0. if mode == 'zero' else wd)
    elif mode in ('plan', 'stage'):
        narrow, gate = native(w0, gate=True)
        arms[f'native_{w0}'] = narrow
        if mode == 'plan':
            arms[f'native_{w1}'], _ = native(w1)
        else:
            m, o = new_fit(p, w0, block, lr, wd)
            out['early_insertion_max_abs'] = add_block(m, o, data[0], p, w1-w0, block)
            arms['early_add'], _ = train_path(m, o, data, H)
        branches(narrow, gate)
    elif mode == 'shuffle':
        shuff = make_data(p, n, block, shuffled=True)
        assert shuff[-1] == data[-1] and np.array_equal(np.sort(shuff[2]), np.sort(data[2]))
        for w in (w0, w1):
            arms[f'native_{w}'], _ = native(w, dat=shuff, fit_only=True)
    else:
        raise ValueError(mode)
    return out
