"""Assemble reproducibility payload without redistributing the Open raw score table."""
import argparse
import json
from pathlib import Path
import shutil

import pandas as pd
import pyarrow.parquet as pq

from .acquire import sha256


def copy_results(output, prepared, case_root, summary, checks):
    output.mkdir(parents=True,exist_ok=False)
    for bank in ('mteb','open'):
        dst=output/'prepared'/bank
        shutil.copytree(prepared/bank,dst)
        if bank=='open':
            (dst/'scores.parquet').unlink()
            p=dst/'rows.parquet'
            r=pd.read_parquet(p).drop(columns=['base_field','submitted','precision','raw_id'])
            r.to_parquet(p,index=False)
    for path in sorted(case_root.glob('*/*/*/fold*/DONE.json')):
        pre=path.parent
        d=output/'cases'/pre.relative_to(case_root)
        d.mkdir(parents=True,exist_ok=False)
        for f in pre.iterdir():
            if f.name=='cases.parquet' and pre.relative_to(case_root).parts[0]=='open':
                schema=pq.read_schema(f)
                without_truth=[c for c in schema.names if c!='truth']
                z=pq.read_table(f,columns=without_truth)
                pq.write_table(z,d/f.name,compression='zstd')
                assert pq.read_metadata(d/f.name).num_rows==pq.read_metadata(f).num_rows
            elif f.is_file():
                shutil.copy2(f,d/f.name)
    shutil.copytree(summary,output/'summary')
    shutil.copytree(checks,output/'checks')
    files=[dict(path=str(p.relative_to(output)),bytes=p.stat().st_size,sha256=sha256(p))
           for p in sorted(output.rglob('*')) if p.is_file()]
    (output/'manifest.json').write_text(json.dumps({'files':files},indent=2,sort_keys=True)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ['output','prepared','cases','summary','checks']:
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    copy_results(a.output,a.prepared,a.cases,a.summary,a.checks)
