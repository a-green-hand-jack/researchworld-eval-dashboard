"""Generate the main-experiment cell files and shards (python3 configs/make_configs.py).

Experiment ids (seed offset = 100*id so experiments have independent seeds; within an experiment `seed` r is
shared across cells, i.e. same split seed and same init stream per shape: pairing is intended for the s- and
lr/wd-sweeps and harmless elsewhere).
"""
import json, os, math
HERE = os.path.dirname(os.path.abspath(__file__))
P = 59
NORM0 = 62.0   # ||theta_0|| of the standard model at d=64,w=128 (measured in the pilot: 61.6-62.8)
cells = []


def seeds(exp, n):
    return [100 * exp + r for r in range(n)]


def cell(name, exp, n, w, d=None, alpha=0.6, steps=20000, lr=1e-3, wd=1.0, s=1.0, **kw):
    d = d if d is not None else max(16, w // 2)
    g = dict(seed=seeds(exp, n), s=[s], wd=[wd], lr=[lr])
    g.update(kw.pop('grid_extra', {}))
    cells.append(dict(name=name, exp=exp, p=P, alpha=alpha, d=d, w=w, steps=steps, grid=g, **kw))


# E1: width x parametrization (P2/P3): tied d = w/2 (min 16)
for w in (32, 64, 128, 256, 512):
    st = 12000 if w == 512 else 20000
    cell(f'E1_std_w{w}', 1, 10, w, steps=st)
    cell(f'E1_norm_w{w}', 1, 10, w, steps=st, grid_extra=dict(norm0=[NORM0]))
    cell(f'E1_mup_w{w}', 1, 10, w, steps=st, param='mup', w_ref=128)
# E1b: Kumar-style output multiplier at w=128 (uncentered: logits = g f; centered: g (f - f0))
for g_ in (0.25, 0.5, 2.0, 4.0, 8.0):
    cell(f'E1b_gam{g_}_w128', 2, 8, 128, steps=30000, grid_extra=dict(gamma=[g_]))
for g_ in (1.0, 4.0, 16.0):
    cell(f'E1b_cen{g_}_w128', 2, 8, 128, steps=30000, center=True, grid_extra=dict(gamma=[g_]))
# E2: init-scale intervention (P4b), paired seeds across s
for w in (64, 128, 256):
    for s in (0.125, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0):
        cell(f'E2_s{s}_w{w}', 3, 8, w, steps=30000, s=s)
# E2b: wd sweep and lr x wd factorial (is lr*wd the clock variable?)
for wd in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
    cell(f'E2b_wd{wd}_w128', 4, 8, 128, steps=60000 if wd < 0.5 else 30000, wd=wd)
for lr in (3e-4, 1e-3, 3e-3):
    for c in (0.5e-3, 1e-3, 2e-3):
        wd = c / lr
        cell(f'E2c_lr{lr:g}_c{c:g}_w128', 5, 8, 128, steps=int(min(80000, 30000 * 1e-3 / c * (1e-3 / lr) ** 0.5 * 2)), lr=lr, wd=wd)
# E3: capacity gate (P1): random labels (fit only, wd=0) and true labels at the grokking wd, small widths
for alpha in (0.3, 0.45, 0.6, 0.75):
    for w in (8, 12, 16, 24, 32, 48, 64, 96):
        d = max(8, w // 2)
        cell(f'E3rand_a{alpha}_w{w}', 6, 6, w, d=d, alpha=alpha, steps=40000, wd=0.0, labels='random', done_rule='fit')
        cell(f'E3true_a{alpha}_w{w}', 7, 6, w, d=d, alpha=alpha, steps=40000)
# E4: shapes at fixed alpha (embedding dim d x hidden width w): params-matched shapes for P5 and gate separation
for d in (16, 32, 64, 128):
    for w in (32, 64, 128, 256):
        cell(f'E4_d{d}_w{w}', 8, 8, w, d=d, steps=30000)
# E5: data fraction alpha x width (circuit-efficiency / D_crit view)
for alpha in (0.4, 0.5, 0.7, 0.8):
    for w in (64, 128, 256):
        cell(f'E5_a{alpha}_w{w}', 9, 6, w, alpha=alpha, steps=60000 if alpha < 0.5 else 30000)

# ---- added after requests from presentation/story (C-map width x alpha / width x wd; C1 at >=2 wd) ----
main_cells = list(cells)
cells.clear()
for alpha in (0.4, 0.5, 0.7, 0.8):
    cell(f'E5_a{alpha}_w32', 9, 6, 32, alpha=alpha, steps=60000 if alpha < 0.5 else 30000)
for w in (64, 128, 256):
    cell(f'E5_a0.3_w{w}', 9, 4, w, alpha=0.3, steps=40000)
for wd in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
    for w in (32, 64, 256):
        cell(f'E2b_wd{wd}_w{w}', 4, 6, w, wd=wd, steps=60000 if wd < 0.5 else 30000)
for wd in (0.5, 2.0):
    for s in (0.25, 0.5, 1.0, 2.0, 4.0, 8.0):
        cell(f'E2w_wd{wd}_s{s}_w128', 10, 8, 128, steps=60000 if wd < 1 else 30000, wd=wd, s=s)
extra_cells = list(cells)
cells[:] = main_cells + extra_cells


def cost(c):
    K = 1
    for v in c['grid'].values():
        K *= len(v)
    return K * c['steps'] / 4 * (2 * c['d'] * c['w'] + c['w'] * P + P * c['d'])

if __name__ == '__main__':
    os.makedirs(os.path.join(HERE, 'shards'), exist_ok=True)
    names = [c['name'] for c in cells]
    assert len(names) == len(set(names))
    json.dump(main_cells, open(os.path.join(HERE, 'main_cells.json'), 'w'), indent=0)
    json.dump(extra_cells, open(os.path.join(HERE, 'extra_cells.json'), 'w'), indent=0)
    for tag, cl, N in (('', main_cells, 40), ('x', extra_cells, 16)):
        shards = [[] for _ in range(N)]; load = [0.0] * N
        for c in sorted(cl, key=cost, reverse=True):
            i = load.index(min(load)); shards[i].append(c); load[i] += cost(c)
        for i, sh in enumerate(shards):
            json.dump(sh, open(os.path.join(HERE, 'shards', f'shard{tag}{i:02d}.json'), 'w'))
        print(tag or 'main', len(cl), 'cells', sum(len(c['grid']['seed']) for c in cl), 'seed-columns; shard loads (rel):', [round(l / max(load), 2) for l in load])
