"""Cells for N5 (idea-repo#8, Brief rev 17/18; design.md "N5"): p=43 replicate above capacity with fresh seeds, a new p=71, and the random-label capacity bracket at p=71.
Writes configs/n5_cells.json (planned cells), configs/n5_split_cells.json (one single-seed cell per seed, named <cell>_seed<s>; merged back by src/merge_cells.py) and
configs/shards_n5/*.json (job files: one per family and seed, widths in sequence).   python3 configs/make_n5.py
Same family as N4: add, alpha=.6, standard init, wd=1, lr=1e-3, d=max(16,w/2), full-batch AdamW, stop at generalisation.
w=320 at p=43 added to the primary grid (Brief rev 19, 13:29 UTC; 10 widths, 80 runs) after the 72 runs of widths 32..256 were launched and before any of their delay values was analysed; same cell family, never a secondary grid.
Seeds: p=43 replicate 2400-2407 (Brief rev 17: 'none used before'; NB the N4 random-label capacity runs used the seed values 2400-2403 for init and split at p=43/97/113/127 -- other labels,
wd=0 -- so the replicate's seeds 2400-2403 at p=43 share the train/test split of the p=43 capacity runs; no delay outcome is shared), p=71 2500-2505, capacity p=71 2700-2703 (new).
Budgets (rev 18 ii): p=43 100 000 steps, p=71 60 000 (raised to 100 000 for the whole p=71 grid if any run at a width above the upper end of the capacity bracket is outcome D).
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
S = lambda s0, n: [s0 + r for r in range(n)]


def cell(name, seeds, p, w, steps, alpha=0.6, wd=1.0, labels='true', **kw):
    c = dict(name=name, exp=seeds[0] // 100, p=p, alpha=alpha, d=max(16, w // 2), w=w, steps=steps, grid=dict(seed=seeds, s=[1.0], wd=[wd], lr=[1e-3]), group='N5')
    if labels == 'random':
        c.update(labels='random', done_rule='fit')
    c.update(kw)
    return c


FAM = {
    'N5add43': [cell(f'N5add43_std_w{w}', S(2400, 8), 43, w, 100000) for w in (32, 48, 64, 80, 96, 128, 160, 192, 256, 320)],
    'N5add71': [cell(f'N5add71_std_w{w}', S(2500, 6), 71, w, 60000) for w in (48, 64, 96, 128, 160, 192, 256, 320, 384)],
    'N5rand71': [cell(f'N5rand71_a0.6_w{w}', S(2700, 4), 71, w, 40000, wd=0.0, labels='random') for w in (32, 48, 64, 96, 128, 192)],
}
cells = [c for v in FAM.values() for c in v]
split = [dict(c, name=f"{c['name']}_seed{s}", grid=dict(c['grid'], seed=[s]), parent=c['name']) for c in cells for s in c['grid']['seed']]

if __name__ == '__main__':
    json.dump(cells, open(os.path.join(HERE, 'n5_cells.json'), 'w'), indent=0)
    json.dump(split, open(os.path.join(HERE, 'n5_split_cells.json'), 'w'), indent=0)
    os.makedirs(os.path.join(HERE, 'shards_n5'), exist_ok=True)
    jobs = {}
    for sc in split:
        jobs.setdefault(f"n5_{sc['name'].split('_')[0]}_s{sc['grid']['seed'][0]}", []).append(sc)
    for k, v in jobs.items():
        json.dump(v, open(os.path.join(HERE, 'shards_n5', k + '.json'), 'w'))
    print(len(cells), 'cells', len(split), 'single-seed runs', len(jobs), 'jobs')
