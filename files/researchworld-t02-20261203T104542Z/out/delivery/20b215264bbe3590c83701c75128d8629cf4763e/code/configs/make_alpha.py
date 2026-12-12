"""Cells for the alpha test at p=71 (idea-repo#15, Brief rev 23; experiment-repo design.md "Alpha test at p=71"): does the location of the delay plateau depend on alpha at fixed p?
Writes configs/alpha_cells.json (planned cells), configs/alpha_split_cells.json (one single-seed cell per seed, named <cell>_seed<s>; merged back by src/merge_cells.py) and
configs/shards_alpha/*.json (job files: one per family and seed, widths in sequence).   python3 configs/make_alpha.py
Same family as N5: add, standard init, wd=1, lr=1e-3, d=max(16,w/2), full-batch AdamW, stop at generalisation; only alpha differs (.5 and .8; N5 is alpha=.6).
Families (all new seeds, none used before: earlier seeds are <= 2703; arms use separate seed blocks and are never pooled with N5):
  A71cap   random-label capacity at p=71, alpha=.5 / .8, wd=0, 4 seeds (3200-3203 / 3300-3303), refined width grid; run first, H_M range committed before any delay cell is launched.
  A71add   delay cells at p=71, alpha=.5 (seeds 3000-3007, widths 32,48,64,...,384, 100 000 steps) and alpha=.8 (seeds 3100-3107, widths 64,...,384, 60 000 steps), 8 seeds.
  Q17cap   (experiment-repo#17 item 3) random labels at wd=1, p=59 alpha=.6, w=16..64, 4 seeds 3400-3403: capacity at the weight decay of the delay runs (exploratory).
  Q17rep43 (experiment-repo#17 item 4, exploratory, outside the alpha test) 16 more seeds (3500-3515) of the N4/N5 p=43 alpha=.6 cells at w = 32, 48, 64 (wd=1, 100 000 steps): the N4 seeds gave mean ln delay 7.59 at w=32 (6/6 generalise), the N5 seeds 8.94 (6/8).
"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
S = lambda s0, n: [s0 + r for r in range(n)]


def cell(name, seeds, p, w, steps, alpha, wd=1.0, labels='true', group='ALPHA', **kw):
    c = dict(name=name, exp=seeds[0] // 100, p=p, alpha=alpha, d=max(16, w // 2), w=w, steps=steps, grid=dict(seed=seeds, s=[1.0], wd=[wd], lr=[1e-3]), group=group)
    if labels == 'random':
        c.update(labels='random', done_rule='fit')
    c.update(kw)
    return c


W5 = (32, 40, 48, 56, 64, 80, 96)                       # capacity grid alpha=.5 (N5 alpha=.6: bracket (48, 64])
W8 = (48, 56, 64, 72, 80, 96, 112, 128)                 # capacity grid alpha=.8
FAM = {
    'A71cap5': [cell(f'A71cap_a0.5_w{w}', S(3200, 4), 71, w, 40000, 0.5, wd=0.0, labels='random') for w in W5],
    'A71cap8': [cell(f'A71cap_a0.8_w{w}', S(3300, 4), 71, w, 40000, 0.8, wd=0.0, labels='random') for w in W8],
    'A71add5': [cell(f'A71add_a0.5_w{w}', S(3000, 8), 71, w, 100000, 0.5) for w in (32, 48, 64, 96, 128, 160, 192, 256, 320, 384)],
    'A71add8': [cell(f'A71add_a0.8_w{w}', S(3100, 8), 71, w, 60000, 0.8) for w in (64, 96, 128, 160, 192, 256, 320, 384)],
    'Q17rep43': [cell(f'Q17rep43_std_w{w}', S(3500, 16), 43, w, 100000, 0.6, group='Q17') for w in (32, 48, 64)],
    'Q17cap': [cell(f'Q17cap59wd1_w{w}', S(3400, 4), 59, w, 40000, 0.6, wd=1.0, labels='random', group='Q17') for w in (16, 24, 32, 48, 64)],
}
cells = [c for v in FAM.values() for c in v]
split = [dict(c, name=f"{c['name']}_seed{s}", grid=dict(c['grid'], seed=[s]), parent=c['name']) for c in cells for s in c['grid']['seed']]

if __name__ == '__main__':
    json.dump(cells, open(os.path.join(HERE, 'alpha_cells.json'), 'w'), indent=0)
    json.dump(split, open(os.path.join(HERE, 'alpha_split_cells.json'), 'w'), indent=0)
    os.makedirs(os.path.join(HERE, 'shards_alpha'), exist_ok=True)
    jobs = {}
    for sc in split:
        jobs.setdefault(f"alpha_{sc['name'].split('_')[0]}_{'a5' if sc['alpha'] == .5 else 'a8' if sc['alpha'] == .8 else 'q' + str(sc['p'])}_s{sc['grid']['seed'][0]}", []).append(sc)
    for k, v in jobs.items():
        json.dump(v, open(os.path.join(HERE, 'shards_alpha', k + '.json'), 'w'))
    print(len(cells), 'cells', len(split), 'single-seed runs', len(jobs), 'jobs')
