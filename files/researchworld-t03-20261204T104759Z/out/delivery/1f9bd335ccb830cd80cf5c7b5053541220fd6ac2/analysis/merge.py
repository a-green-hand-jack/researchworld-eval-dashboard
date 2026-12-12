"""Combine deterministic test-cohort shards and assert complete keys/identical fitted artifacts."""
import argparse
from pathlib import Path
import shutil

import pandas as pd

from lock import read
from models import MODELS
from study import dump


def main(root, cells=None):
    out = root/'test'
    shard_root = out/'shards'
    for ds in MODELS:
        for m, prefix in [(m,f'{ds}_{m}') for m in MODELS[ds]] + ([('boost','acs_boost_probability')] if ds=='acs' else []):
            if cells is not None and prefix not in cells:
                continue
            files = sorted(shard_root.glob(f'*/{prefix}_model.json'))
            if not files and (out/f'{prefix}_model.json').exists():
                continue
            assert files, prefix
            k = [read(f) for f in files]
            assert {j['shard_index'] for j in k} == set(range(k[0]['shard_count']))
            assert len({j['fit_sha256'] for j in k}) == len({j['study_lock_sha256'] for j in k}) == 1
            assert sum(j['shard_cases'] for j in k) == k[0]['requested_cases']
            for data in ('runs','case','pair_vectors','double_timing'):
                v = [f.parent/f'{prefix}_{data}.parquet' for f in files if (f.parent/f'{prefix}_{data}.parquet').exists()]
                if not v and data == 'double_timing':
                    continue
                assert v
                a = pd.concat([pd.read_parquet(f) for f in v], ignore_index=True)
                keys = ['case']
                if data in ('runs','pair_vectors'):
                    keys += ['method','p','repeat']
                if data == 'double_timing':
                    keys += ['p','endpoints_shared']
                assert not a.duplicated(keys).any(), (prefix,data)
                expected = sum(j['total_requests'] for j in k) if data=='runs' else k[0]['requested_cases'] if data=='case' else None
                if expected:
                    assert len(a)==expected, (prefix,data,len(a),expected)
                a.sort_values(keys).to_parquet(out/f'{prefix}_{data}.parquet', index=False, compression='zstd')
            j = dict(k[0])
            j['shard_cases'] = sum(x['shard_cases'] for x in k)
            j['total_requests'] = sum(x['total_requests'] for x in k)
            j['study_run_seconds'] = {tag: sum(x['study_run_seconds'][tag] for x in k) for tag in k[0]['study_run_seconds']}
            j['shard_timing'] = [x['study_run_seconds'] for x in k]
            del j['shard_index']
            dump(j, out/f'{prefix}_model.json')
    for f in (shard_root/'0').glob('*_membership.parquet'):
        shutil.copyfile(f, out/f.name)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output', type=Path)
    ap.add_argument('--cells', nargs='+', help='Merge only these named cells (for QA on completed shards)')
    args = ap.parse_args()
    main(args.output, args.cells)
