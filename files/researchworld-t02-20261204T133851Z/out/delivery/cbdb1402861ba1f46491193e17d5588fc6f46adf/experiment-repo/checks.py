#!/usr/bin/env python3
"""Deterministic tests of the task, gradients, AdamW, intervention and replay."""
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import torch
import torch.nn.functional as F

from train import BETA1, BETA2, EPS, forward, gradients, initial, problem, train_run, update


def verify_splits():
    p = 31
    d, held, unseen, tr, ho = problem(p, 67656)
    tperm = problem(p, 67656, 15)[0]
    assert len(tr) == 480 and len(ho) == 481
    assert np.array_equal(np.sort(np.r_[tr, ho]), np.arange(p*p))
    assert torch.equal(d[2].sort().values, tperm[2].sort().values)
    assert not torch.equal(d[2], tperm[2])
    assert torch.equal(unseen, ~torch.isin(held[1]*p+held[0], torch.tensor(tr)))
    assert bool(unseen[held[0] == held[1]].all())


def verify_updates():
    checks = {}
    for m in (64, 256):
        p = 13
        train = problem(p, 64)[0]
        step_scale = math.sqrt(64/m)
        po = initial(p, m, 42)
        local_native, local_scaled = ([q.clone() for q in po] for _ in range(2))
        rw = po[2] / step_scale
        # AdamW reparameterization: W=s*A; grad_A=s*grad_W and eps_A=s*eps.
        tr_native = [q.clone().requires_grad_() for q in po]
        tr_scaled = [q.clone().requires_grad_() for q in (*po[:2], rw)]
        assert torch.equal(forward(local_native, *train[:2])[2],
                           forward(local_scaled, *train[:2])[2])
        assert torch.equal(po[2], tr_scaled[2] * step_scale)
        lr, wd = .01, 1
        result = {}
        for name, ours, opt_q, scale in (('native', local_native, tr_native, 1.),
                                         ('scaled', local_scaled, tr_scaled, step_scale)):
            opt = torch.optim.AdamW([{'params': opt_q[:2]},
                                     {'params': [opt_q[-1]], 'eps': scale*EPS}],
                                    lr=lr, betas=(BETA1,BETA2), eps=EPS, weight_decay=wd,
                                    foreach=False, fused=False)
            m1 = [torch.zeros_like(q) for q in ours]
            m2 = [torch.zeros_like(q) for q in ours]
            max_grad_diff = max_param_diff = 0.
            for t in range(1, 21):
                opt.zero_grad(set_to_none=True)
                eff = [opt_q[0], opt_q[1], opt_q[2]*scale]
                F.cross_entropy(forward(eff, *train[:2])[2], train[2]).backward()
                g = gradients(ours, train)
                gg = [opt_q[0].grad, opt_q[1].grad, opt_q[2].grad / scale]
                for x,y in zip(g,gg):
                    max_grad_diff = max(max_grad_diff, float((x-y).abs().max()))
                    torch.testing.assert_close(x,y,atol=5e-7,rtol=2e-5)
                size = update(ours, m1, m2, g, t, lr, wd, scale, measure=True)
                opt.step()
                after = [opt_q[0].detach(), opt_q[1].detach(), opt_q[2].detach()*scale]
                for x,y in zip(ours,after):
                    max_param_diff = max(max_param_diff, float((x-y).abs().max()))
                    torch.testing.assert_close(x,y,atol=2e-6,rtol=2e-5)
                if t == 1:
                    result[f'{name}_first_adaptive_rms'] = size
            result[f'{name}_max_abs_grad_diff_vs_torch'] = max_grad_diff
            result[f'{name}_max_abs_param_diff_vs_torch'] = max_param_diff
        pure_contraction = []
        for scale in (1.,step_scale):
            q = [x.clone() for x in po]
            zeros = lambda: [torch.zeros_like(x) for x in q]
            update(q, zeros(), zeros(), zeros(), 1, lr, wd, scale)
            pure_contraction.append(q)
        assert all(torch.equal(x,y*(1-lr*wd)) and torch.equal(x,z)
                   for x,y,z in zip(pure_contraction[0],po,pure_contraction[1]))
        if m == 64:
            assert all(torch.equal(a,b) for a,b in zip(local_native,local_scaled))
        assert result['scaled_first_adaptive_rms'] == step_scale * result['native_first_adaptive_rms']
        checks[m] = result
    return checks


def verify_resume_and_freeze():
    with TemporaryDirectory() as d:
        d = Path(d)
        args = dict(p=7,width=32,lr=.01,decay=1.,cadence=5,horizon=30,
                    save_horizon=True,policy='native',namespace='pilot',block=139)
        train_run(args, d/'a')
        train_run(dict(args,horizon=60),d/'b',checkpoint=d/'a'/'horizon.pt')
        train_run(dict(args,horizon=60),d/'c')
        train_run(dict(args,horizon=60),d/'f',fork_state=d/'a'/'horizon.pt')
        a,b,c,f = [torch.load(d/k/'horizon.pt',weights_only=True) for k in 'abcf']
        for key in ('theta','m1','m2'):
            assert all(torch.equal(x,y) for x,y in zip(b[key],c[key]))
            assert all(torch.equal(x,y) for x,y in zip(a[key][:2],f[key][:2]))
        assert not torch.equal(a['theta'][2], f['theta'][2])
        rows = lambda k:(d/k/'trace.csv').read_text().splitlines()
        assert rows('a')+rows('b')[1:] == rows('c')
        assert rows('a')[-1] == rows('f')[1]


def main():
    torch.set_num_threads(1)
    verify_splits()
    result = dict(split_checks='pass', optimizer=verify_updates())
    verify_resume_and_freeze()
    result['resume_and_freeze_checks'] = 'pass'
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
