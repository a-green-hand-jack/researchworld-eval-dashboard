"""Scope / validation cells added after the Outline rev 3-7 and the Brief rev 7 decision (idea-repo#5), written to
configs/scope_cells.json and configs/shards/shardy*.json  (python3 configs/make_scope.py).
Written separately from make_configs.py so the shard files of the running main jobs are not touched.
  E1fit : same seeds/shapes as E1 (exp 1), evaluation every 5 steps, stop at train acc>=.99 (resolution of t_fit; Brief N3)
  E0    : wd=0 survival curves across widths (C0: a no-grokking cell must not be a short budget)
  E6    : p=97 slice: E1-standard, E2 (init-scale) at w=128, E3 (random-label capacity and true labels)
  E7    : other operations (x-y, x^2+y^2) at p=59: E1-standard widths, E2 at w=128 (sub only)
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
cells = []


def seeds(exp, n):
    return [100 * exp + r for r in range(n)]


def cell(name, exp, n, w, d=None, p=59, alpha=0.6, steps=20000, lr=1e-3, wd=1.0, s=1.0, group='', **kw):
    d = d if d is not None else max(16, w // 2)
    g = dict(seed=seeds(exp, n), s=[s], wd=[wd], lr=[lr])
    g.update(kw.pop('grid_extra', {}))
    cells.append(dict(name=name, exp=exp, p=p, alpha=alpha, d=d, w=w, steps=steps, grid=g, group=group, **kw))


NORM0 = 62.0
FITSTEPS = {32: 4000, 64: 2500, 128: 1200, 256: 800, 512: 600}
for w in (32, 64, 128, 256, 512):
    cell(f'E1fit_std_w{w}', 1, 10, w, steps=FITSTEPS[w], eval_every=5, done_rule='fit', group='fit')
    cell(f'E1fit_norm_w{w}', 1, 10, w, steps=FITSTEPS[w], eval_every=5, done_rule='fit', group='fit', grid_extra=dict(norm0=[NORM0]))
    cell(f'E1fit_mup_w{w}', 1, 10, w, steps=FITSTEPS[w], eval_every=5, done_rule='fit', group='fit', param='mup', w_ref=128)
for w in (32, 64, 128, 256):
    cell(f'E0_wd0_w{w}', 11, 6, w, steps=60000, wd=0.0, group='wd0')
for w in (64, 128, 256):
    cell(f'E6add97_std_w{w}', 12, 6, w, p=97, steps=40000, group='p97')
for s in (0.25, 0.5, 1.0, 2.0, 4.0):
    cell(f'E6add97_s{s}_w128', 13, 6, 128, p=97, s=s, steps=40000, group='p97')
for alpha in (0.3, 0.6):
    for w in (12, 16, 24, 32, 48, 64, 96):
        cell(f'E6rand97_a{alpha}_w{w}', 14, 4, w, d=max(8, w // 2), p=97, alpha=alpha, steps=40000, wd=0.0, labels='random', done_rule='fit', group='p97')
    for w in (16, 24, 32, 48, 64):
        cell(f'E6true97_a{alpha}_w{w}', 15, 4, w, d=max(8, w // 2), p=97, alpha=alpha, steps=40000, group='p97')
for op in ('sub', 'sq'):
    for w in (64, 128, 256):
        cell(f'E7{op}_std_w{w}', 16 if op == 'sub' else 17, 6, w, op=op, steps=40000, group='op')
for s in (0.25, 0.5, 1.0, 2.0, 4.0):
    cell(f'E7sub_s{s}_w128', 18, 6, 128, op='sub', s=s, steps=40000, group='op')


def cost(c):
    K = 1
    for v in c['grid'].values():
        K *= len(v)
    P = c['p']
    return K * c['steps'] * (c['eval_every'] if False else 1) / 4 * (2 * c['d'] * c['w'] + c['w'] * P + P * c['d']) * (P / 59) ** 2


if __name__ == '__main__':
    names = [c['name'] for c in cells]
    assert len(names) == len(set(names))
    json.dump(cells, open(os.path.join(HERE, 'scope_cells.json'), 'w'), indent=0)
    plan = dict(fit=3, wd0=4, p97=5, op=3)
    for grp, N in plan.items():
        cl = [c for c in cells if c['group'] == grp]
        shards = [[] for _ in range(N)]; load = [0.0] * N
        for c in sorted(cl, key=cost, reverse=True):
            i = load.index(min(load)); shards[i].append(c); load[i] += cost(c)
        for i, sh in enumerate(shards):
            json.dump(sh, open(os.path.join(HERE, 'shards', f'shardy_{grp}{i}.json'), 'w'))
        print(grp, len(cl), 'cells', sum(len(c['grid']['seed']) for c in cl), 'model-runs; rel loads', [round(l / max(load), 2) for l in load])
