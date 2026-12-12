"""Cells for N4 (idea-repo#8, Brief rev 12; design.md "N4"): where is the delay hump vs p at alpha=.6.
Writes configs/n4_cells.json (planned cells, 6 or 4 seeds), configs/n4_split_cells.json (one single-seed cell per seed, named <cell>_seed<s>; merged back by
src/merge_cells.py) and configs/shards_n4/*.json (job files).   python3 configs/make_n4.py
Same lr=1e-3, wd=1, standard init, d=max(16,w/2) as E1/E6/N1.  Seeds: p=127 2200-2205 (exp 22), p=43 2300-2305 (exp 23), capacity 2400-2403 (exp 24),
fill-ins use the seeds of the neighbouring cells of the same slice (E6add97/N1add97 1200-1205, N1add113 2100-2105, E1 100-109), so rep indices line up.
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
cells = []


def cell(name, seeds, p, w, steps, alpha=0.6, wd=1.0, labels='true', **kw):
    c = dict(name=name, exp=seeds[0] // 100, p=p, alpha=alpha, d=max(16, w // 2), w=w, steps=steps, grid=dict(seed=seeds, s=[1.0], wd=[wd], lr=[1e-3]), group='N4')
    if labels == 'random':
        c.update(labels='random', done_rule='fit')
    c.update(kw)
    cells.append(c)


S = lambda s0, n: [s0 + r for r in range(n)]
for w in (96, 128, 192, 256, 320, 384, 512, 640):
    cell(f'N4add127_std_w{w}', S(2200, 6), 127, w, 40000)
for w in (16, 24, 32, 48, 64, 96, 128, 192):
    cell(f'N4add43_std_w{w}', S(2300, 6), 43, w, 100000)
CAP = {97: (128, 192, 256), 113: (48, 64, 96, 128, 192), 127: (64, 96, 128, 192, 256), 43: (8, 12, 16, 24, 32, 48)}
for p, ws in CAP.items():
    for w in ws:
        cell(f'N4rand{p}_a0.6_w{w}', S(2400, 4), p, w, 40000, wd=0.0, labels='random')
for p, ws, s0, n, name in ((97, (192, 320), 1200, 6, 'N4fill97_std'), (113, (192, 320, 384), 2100, 6, 'N4fill113_std'), (59, (192, 384), 100, 10, 'N4fill59_std')):
    for w in ws:
        cell(f'{name}_w{w}', S(s0, n), p, w, 40000, group='N4fill')

# p=43 extension (Brief rev 15, idea-repo#8 comment of 08:15): w=256, 320, the seeds of the frozen p=43 cells; written to separate files, the frozen files are untouched
ext_cells = [c for c in cells[:0]]
_n = len(cells)
for w in (256, 320):
    cell(f'N4add43_std_w{w}', S(2300, 6), 43, w, 100000, group='N4ext')
ext_cells = cells[_n:]; del cells[_n:]

split = []
for c in cells:
    for s in c['grid']['seed']:
        split.append(dict(c, name=f"{c['name']}_seed{s}", grid=dict(c['grid'], seed=[s]), parent=c['name']))

if __name__ == '__main__':
    json.dump(cells, open(os.path.join(HERE, 'n4_cells.json'), 'w'), indent=0)
    json.dump(split, open(os.path.join(HERE, 'n4_split_cells.json'), 'w'), indent=0)
    os.makedirs(os.path.join(HERE, 'shards_n4'), exist_ok=True)
    jobs = {}
    for sc in split:           # one job per (family, seed): the widths of one seed in sequence
        s = sc['grid']['seed'][0]
        fam = 'cap' if sc.get('labels') == 'random' else sc['name'].split('_')[0]
        jobs.setdefault(f'n4_{fam}_s{s}', []).append(sc)
    for k, v in jobs.items():
        json.dump(v, open(os.path.join(HERE, 'shards_n4', k + '.json'), 'w'))
    json.dump(ext_cells, open(os.path.join(HERE, 'n4_ext_cells.json'), 'w'), indent=0)
    ext_split = [dict(c, name=f"{c['name']}_seed{sd}", grid=dict(c['grid'], seed=[sd]), parent=c['name']) for c in ext_cells for sd in c['grid']['seed']]
    json.dump(ext_split, open(os.path.join(HERE, 'n4_ext_split_cells.json'), 'w'), indent=0)
    os.makedirs(os.path.join(HERE, 'shards_n4ext'), exist_ok=True)
    for sd in S(2300, 6):                                  # one job per seed: w=256 then w=320
        json.dump([x for x in ext_split if x['grid']['seed'] == [sd]], open(os.path.join(HERE, 'shards_n4ext', f'n4ext_N4add43_s{sd}.json'), 'w'))
    print(len(cells), 'cells', len(split), 'single-seed runs', len(jobs), 'jobs')
