"""Cells for the new runs of idea-repo#7 (Brief rev 9): N1 (p=97 add, standard init, alpha=.6, w=512 and 384) and N2 (p=97 add,
standard init, alpha in {.4,.8}, w=64/128/256).  Written to configs/n_cells.json (the planned 6-seed cells) and
configs/n_split_cells.json (one single-seed cell per seed, named <cell>_seed<s>; models are independent in a batch, tests/test_grok.py,
so the split is bookkeeping: src/merge_cells.py stacks them into <cell>.npz).   python3 configs/make_new.py
Same lr=1e-3, wd=1, p=97, d=max(16,w/2), 40000-step budget and gen-stop rule as E6add97.
Seeds: N1 uses the E6add97 seeds 1200-1205 (same splits as the w=64/128/256 cells: the width series is paired by seed);
N2 uses seeds 2000-2005 (exp 20) at both alphas and every width, so the alpha=.4 and .8 runs of one seed share the init and have nested train sets (paired contrast of b).
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
cells = []


def cell(name, seeds, w, alpha=0.6, steps=40000, p=97):
    cells.append(dict(name=name, exp=seeds[0] // 100, p=p, alpha=alpha, d=max(16, w // 2), w=w, steps=steps,
                      grid=dict(seed=seeds, s=[1.0], wd=[1.0], lr=[1e-3]), group='N'))


for w in (512, 384):
    cell(f'N1add97_std_w{w}', [1200 + r for r in range(6)], w)
for alpha in (0.4, 0.8):          # same seeds at both alphas and all widths: same init, nested train sets (split = first round(alpha p^2) of one seeded permutation)
    for w in (64, 128, 256):
        cell(f'N2add97_a{alpha}_w{w}', [2000 + r for r in range(6)], w, alpha=alpha)

# Added after Brief rev 10 (idea-repo#7 update, written before these cells ran):
#  N2 low alpha: alpha=.3 at w=64/128/256 (6 seeds, the N2 seeds) and alpha in {.2,.25} at w=64 (4 seeds); budget 100000 steps because t_gen(p=97, alpha=.3, w=64) ~ 26k;
#  N1 optional: p=113 add, alpha=.6, w=64/128/256/512, 6 seeds 2100-2105 (exp 21), budget 40000, standard init, lr=1e-3, wd=1, d=max(16, w/2).
for w in (64, 128, 256):
    cell(f'N2add97_a0.3_w{w}', [2000 + r for r in range(6)], w, alpha=0.3, steps=100000)
for alpha in (0.25, 0.2):
    cell(f'N2add97_a{alpha}_w64', [2000 + r for r in range(4)], 64, alpha=alpha, steps=100000)
for w in (64, 128, 256, 512):
    cell(f'N1add113_std_w{w}', [2100 + r for r in range(6)], w, p=113)

# t_fit at 5-step resolution for the same runs (same seeds, so the same trajectories; evaluation every 5 steps, stop at train acc >= .99): the 20-step grid
# resolves t_fit = 80-160 steps (p=97, w=256-512) to only +-10-25%, which enters the exponent a directly.  Not part of the planned N1/N2 grids.
fit_cells = []
for name, seeds, w, alpha in ([(f'N1fit97_std_w{w}', [1200 + r for r in range(6)], w, 0.6) for w in (64, 128, 256, 384, 512)]
                              + [(f'N2fit97_a{a}_w{w}', [2000 + r for r in range(6)], w, a) for a in (0.4, 0.8) for w in (64, 128, 256)]):
    cell(name, seeds, w, alpha=alpha, steps={64: 3000, 128: 1500, 256: 800, 384: 600, 512: 600}[w] * (2 if alpha == 0.4 else 1))
    cells[-1].update(eval_every=5, done_rule='fit', group='N')
    fit_cells.append(cells.pop())

split = []
for c in cells:
    for s in c['grid']['seed']:
        sc = dict(c, name=f"{c['name']}_seed{s}", grid=dict(c['grid'], seed=[s]), parent=c['name'])
        split.append(sc)

if __name__ == '__main__':
    json.dump(cells, open(os.path.join(HERE, 'n_cells.json'), 'w'), indent=0)
    json.dump(split, open(os.path.join(HERE, 'n_split_cells.json'), 'w'), indent=0)
    json.dump(fit_cells, open(os.path.join(HERE, 'n_fit_cells.json'), 'w'), indent=0)
    # one job file per (seed, group): small cells of a seed in sequence; the expensive ones alone
    os.makedirs(os.path.join(HERE, 'shards_n'), exist_ok=True)
    jobs = {}
    for sc in split:
        s = sc['grid']['seed'][0]
        if sc['name'].startswith('N2add97_a0.3_w256'): key = f'n2a03w256_s{s}'
        elif sc['name'].startswith('N2add97_a0.3'): key = f'n2a03small_s{s}'
        elif sc['alpha'] in (0.2, 0.25): key = f'n2low_s{s}'
        elif sc['p'] == 113 and sc['w'] == 512: key = f'n1p113w512_s{s}'
        elif sc['p'] == 113 and sc['w'] == 256: key = f'n1p113w256_s{s}'
        elif sc['p'] == 113: key = f'n1p113small_s{s}'
        elif sc['name'].startswith('N1add97_std_w512'): key = f'n1w512_s{s}'
        elif sc['name'].startswith('N1add97_std_w384'): key = f'n1w384_s{s}'
        elif sc['alpha'] == 0.4 and sc['w'] == 256: key = f'n2a04w256_s{s}'
        elif sc['alpha'] == 0.8: key = f'n2a08_s{s}'
        else: key = f'n2small_s{s}'
        jobs.setdefault(key, []).append(sc)
    for k, v in jobs.items():
        json.dump(v, open(os.path.join(HERE, 'shards_n', k + '.json'), 'w'))
    print({k: [c['name'] for c in v] for k, v in jobs.items() if k.endswith('1200') or k.endswith('2000')})
