"""Which planned cells exist: results/main_manifest.csv (cell, exp, planned runs, runs present).  A hand-off table is
complete only when every planned cell is present (python3 src/manifest.py results/main results/main_manifest.csv)."""
import sys, os, json, glob
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
rows = []
for f in ('main_cells.json', 'extra_cells.json', 'scope_cells.json', 'n_cells.json', 'n_fit_cells.json', 'n4_cells.json', 'n4_ext_cells.json', 'n5_cells.json', 'alpha_cells.json', 'transformer_cells.json'):
    for c in json.load(open(os.path.join(HERE, '..', 'configs', f))):
        K = 1
        for v in c.get('grid', {}).values():
            K *= len(v)
        rows.append(dict(cell=c['name'], exp=c.get('exp', c['name'].split('_')[0]), planned_runs=K, config_file=f,
                         present=os.path.exists(os.path.join(sys.argv[1], c['name'] + '.npz'))))
m = pd.DataFrame(rows)
assert m.cell.is_unique
planned = set(m.cell)
extra = [os.path.basename(p)[:-4] for p in glob.glob(os.path.join(sys.argv[1], '*.npz')) if os.path.basename(p)[:-4] not in planned]
m.to_csv(sys.argv[2], index=False)
print(f'{m.present.sum()}/{len(m)} cells present ({m.planned_runs[m.present].sum()}/{m.planned_runs.sum()} runs); unplanned files: {extra}')
