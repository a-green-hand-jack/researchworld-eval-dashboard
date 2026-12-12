"""Verify full scientific equality of the delivered bundle against a clean generated run."""
import argparse
import csv
from pathlib import Path
import json
import numpy as np
from auditstudy.data import CELLS,digest,ROOT


def read_csv(path,drop):
    with path.open(newline='') as f:
        return [{k:v for k,v in r.items() if k not in drop} for r in csv.DictReader(f)]


def all_npz(base):
    return {p.relative_to(base) for p in base.glob('*/*.npz')}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data-dir',type=Path,required=True)
    p.add_argument('--frozen',type=Path,required=True); p.add_argument('--replay',type=Path,required=True)
    a=p.parse_args()
    runtime={'warm_ns','setup_ns','ns'}
    files=all_npz(a.frozen/'draws'); assert files==all_npz(a.replay/'draws')
    fits=0; records=0
    for f in files:
        with np.load(a.frozen/'draws'/f,allow_pickle=False) as x, np.load(a.replay/'draws'/f,allow_pickle=False) as y:
            assert set(x.files)==set(y.files)
            for k in x.files:
                if k in runtime: continue
                np.testing.assert_array_equal(x[k],y[k],err_msg=f'{f}: {k}')
            records+=len(x['rep']); fits+=x['fit'].shape[0]*x['fit'].shape[1]
    skip={'cells.csv':{'setup_s','warm_s'},'methods.csv':{'mean_method_wall_ms','p95_method_wall_ms'},'contrasts.csv':set()}
    for fname,drop in skip.items():
        assert read_csv(a.frozen/fname,drop)==read_csv(a.replay/'summary'/fname,drop),fname
    cfg=json.loads((ROOT/'config/final.json').read_text())
    assert records==sum(cfg['counts'].values())
    for fname,h in cfg['tables'].items():
        assert digest(a.replay/'tables'/fname)==h
    for fname,h in cfg['inputs'].items():
        assert digest(a.data_dir/fname)==h
    print(json.dumps(dict(shards=len(files),paired_draws=records,method_intervals=fits,
                          rebuilt_tables=len(cfg['tables']),rebuilt_summaries=list(skip),
                          exact_array_match=True,scientific_summary_match=True,
                          omitted_nondeterministic_fields=sorted(runtime|set.union(*skip.values())),fingerprint=cfg['fingerprint']),indent=2))
