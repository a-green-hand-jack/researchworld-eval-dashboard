#!/usr/bin/env python3
"""Reconcile independent simulation job segments without rerunning their cases."""
import argparse
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from audit import budget_ladder
from replay import K_GRID, N_GRID


def merge(stage,parts,out):
    name = {'factorial':'synthetic_search','controlled':'controlled_audit'}[stage]
    start_key,end_key = ('panel_offset','panels') if stage=='factorial' else ('scenario_start','scenario_stop')
    details=[(p,json.loads((p/f'{stage}_runtime.json').read_text())) for p in parts]
    details.sort(key=lambda pair:pair[1][start_key])
    if len({(d['N'],d['trials'],d['stage']) for _,d in details})!=1:
        raise ValueError('incompatible segment metadata')
    next_start=0
    n_rows_expected=0
    for p,d in details:
        if d[start_key]!=next_start:
            raise ValueError('segment gap or overlap')
        if d['stage']!=stage:
            raise ValueError('segment has wrong stage')
        end=d[start_key]+d[end_key] if stage=='factorial' else d[end_key]
        per=(len(N_GRID)*len(K_GRID)*4) if stage=='factorial' else len(budget_ladder(d['N']-128))
        n_rows=(end-next_start)*d['trials']*per
        obj=pq.ParquetFile(p/(name+'.parquet'))
        if obj.metadata.num_rows!=n_rows:
            raise ValueError(f'incomplete segment: {p}')
        n_rows_expected+=n_rows
        next_start=end
    complete=512 if stage=='factorial' else 32
    if next_start!=complete:
        raise ValueError(f'locked design requires {complete} units')
    out.mkdir(parents=True,exist_ok=True)
    path=out/(name+'.parquet')
    tmp=path.with_suffix('.parquet.tmp')
    if path.exists() or tmp.exists():
        raise FileExistsError(path)
    writer=None
    try:
        for p,d in details:
            obj=pq.ParquetFile(p/(name+'.parquet'))
            if stage=='factorial':
                # Many per-panel source row groups are tiny; compact them but
                # never change a row. Controlled source groups index scenarios.
                chunks=(pa.Table.from_batches([b]) for b in obj.iter_batches(batch_size=32768,use_threads=False))
            else:
                chunks=(obj.read_row_group(g,use_threads=False) for g in range(obj.num_row_groups))
            for t in chunks:
                if writer is None:
                    writer=pq.ParquetWriter(tmp,t.schema,compression='zstd')
                writer.write_table(t)
    finally:
        if writer is not None:
            writer.close()
    if pq.ParquetFile(tmp).metadata.num_rows!=n_rows_expected:
        raise ValueError('row count changed in merge')
    tmp.replace(path)
    if stage=='factorial':
        diag=pd.concat([pd.read_csv(p/'synthetic_panel_diagnostics.csv') for p,_ in details],ignore_index=True)
        if len(diag)!=complete*4 or diag.duplicated(['panel_id','scenario']).any() or set(diag.panel_id)!=set(range(1,complete+1)):
            raise ValueError('missing/duplicate simulated panel diagnostics')
        diag.to_csv(out/'synthetic_panel_diagnostics.csv',index=False)
    md=dict(stage=stage,rows=n_rows_expected,bytes=path.stat().st_size,
            process_cpu_seconds=sum(d['process_cpu_seconds'] for _,d in details),
            sum_stage_elapsed_seconds=sum(d['elapsed_seconds'] for _,d in details),segments=[d for _,d in details])
    (out/f'{stage}_runtime.json').write_text(json.dumps(md,indent=2)+'\n')
    print(md)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('stage',choices=['factorial','controlled'])
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('parts',nargs='+',type=Path)
    a=p.parse_args()
    merge(a.stage,a.parts,a.out)


if __name__=='__main__':
    main()
