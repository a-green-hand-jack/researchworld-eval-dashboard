"""Consolidate only verified plan-keyed shards into a compact portable ledger."""
import argparse
import json
import platform
import shutil
import sys
from pathlib import Path
from importlib.metadata import version

from .run import read_plan, shard_locations, source_hash, expected, validate_shard, write_json, validate_keys, SCHEMAS
from .graphs import sha
import pyarrow.parquet as pq


def collect(plan_path, root, dest):
    plan=read_plan(plan_path)
    dest.mkdir(parents=True,exist_ok=True)
    fingerprint=dict(worker_sha256=source_hash(),plan_sha256=sha(plan_path))
    out=dict(graphs={}, sharding=[], files={}, fingerprint=fingerprint,phase=plan['phase'],
             runtime=dict(python=platform.python_version(),machine=platform.machine(),
                          packages={k:version(k) for k in ('numpy','scipy','networkx','pyarrow','pandas')}))
    for spec in plan['graphs']:
        name=spec['graph']
        base=dest/'ledger'/name
        base.mkdir(parents=True,exist_ok=True)
        graph_meta=json.loads((root/name/'metadata.json').read_text())
        if graph_meta['fingerprint']!=fingerprint:
            raise ValueError('stale metadata '+name)
        out['graphs'][name]=graph_meta
        writers={kind:pq.ParquetWriter(base/(kind+'.parquet.tmp'),s,compression='zstd',compression_level=6)
                 for kind,s in SCHEMAS.items()}
        nrows=dict.fromkeys(writers,0)
        try:
            for g,d,first,stop,shard in shard_locations(root,plan,[spec]):
                want=expected(g,d,first,stop)
                if not validate_shard(shard,fingerprint,want):
                    raise ValueError(f'Missing/invalid committed shard: {shard}')
                for kind,writer in writers.items():
                    tbl=pq.read_table(shard/(kind+'.parquet'))
                    validate_keys(kind,tbl,want[kind]); nrows[kind]+=len(tbl)
                    if len(tbl):
                        writer.write_table(tbl)
                out['sharding'].append(json.loads((shard/'receipt.json').read_text()))
        finally:
            for writer in writers.values():
                writer.close()
        for kind in writers:
            f=base/(kind+'.parquet'); f.with_suffix('.parquet.tmp').replace(f)
            out['files'][str(f.relative_to(dest))]=dict(sha256=sha(f),bytes=f.stat().st_size,rows=nrows[kind])
    out['total_replays']=sum(sum(g['reps'].values()) for g in plan['graphs'])
    out['total_rows']={kind:sum(v['rows'] for k,v in out['files'].items() if k.endswith('/'+kind+'.parquet'))
                       for kind in SCHEMAS}
    shutil.copyfile(plan_path,dest/'plan.json')
    write_json(dest/'manifest.json.tmp',out)
    (dest/'manifest.json.tmp').replace(dest/'manifest.json')
    print(out['total_replays'],out['total_rows'])


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for k in ('plan','raw','dest'):
        cli.add_argument('--'+k,type=Path,required=True)
    a=cli.parse_args()
    collect(a.plan,a.raw,a.dest)
