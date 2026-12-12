"""Merge per-seed split cells into the planned cell: merge_cells.py SPLITDIR OUTDIR NAME [NAME ...]

A split cell `NAME_seed<s>.npz` holds one model (same config as NAME, one seed of its grid). The merged
`NAME.npz` stacks the per-model series in seed order and concatenates specs and done_at, so downstream code
sees the cell as if it had run in one batch (models are independent in a batch). Seeds missing from SPLITDIR are
left out: the merged cell then has fewer runs and the manifest reports the shortfall.
"""
import sys, os, json, glob
import numpy as np

if __name__ == '__main__':
    split, out, names = sys.argv[1], sys.argv[2], sys.argv[3:]
    for name in names:
        files = sorted(glob.glob(os.path.join(split, f'{name}_seed*.npz')), key=lambda f: int(f.rsplit('seed', 1)[1][:-4]))
        if not files:
            print(f'{name}: no split cells present'); continue
        zs = [np.load(f, allow_pickle=True) for f in files]
        metas = [json.loads(str(z['meta'])) for z in zs]
        keys = [k for k in zs[0].files if k not in ('steps', 'meta')]
        for z in zs:
            assert np.array_equal(z['steps'], zs[0]['steps'])
        meta = {k: v for k, v in metas[0].items() if k not in ('specs', 'info')}
        meta['name'] = name
        meta['specs'] = sum([m['specs'] for m in metas], [])
        meta['info'] = dict(metas[0]['info'], done_at=sum([m['info']['done_at'] for m in metas], []),
                            seconds=sum(m['info']['seconds'] for m in metas), merged_from=[os.path.basename(f) for f in files])
        np.savez_compressed(os.path.join(out, name + '.npz'), steps=zs[0]['steps'], meta=json.dumps(meta),
                            **{k: np.concatenate([z[k] for z in zs], 0) for k in keys})
        print(f'{name}: merged {len(files)} runs')
