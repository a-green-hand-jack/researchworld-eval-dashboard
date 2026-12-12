"""Summarize actual experimental resources without conflating timing or call units."""
import argparse
import json
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq

from .infer import atomic_json


def run(art, resource_snapshots, out, assets=None, raw_inference=None):
    by_ref={}
    board={}
    for path in resource_snapshots:
        board=json.loads(path.read_text())
        for x in board['tracked']+board['ended']:
            if x['member']=='experiment-repo':
                by_ref[x['ref']]={k:x.get(k) for k in ('ref','note','created_at','closed_at','state','ran','spend')}
    jobs=sorted(by_ref.values(),key=lambda x:x['created_at'])
    pilot=json.loads((art/'preflight/pilot.json').read_text())
    actual={'retained_artifact_bytes':sum(f.stat().st_size for f in art.rglob('*') if f.is_file()),
            'pilot':{k:pilot[k] for k in ('n_cases','calls','failed','retry_failures','logical_input_tokens',
              'prefill_input_tokens','output_tokens','cold_comparisons','cpu_s_total','wall_s_by_process',
              'peak_rss_MiB_by_process')},'scheduled_jobs':jobs,
            'resource_aggregate_CPU_s':board.get('used',{}).get('spend'),
            'per_job_CPU_s_visible_in_retained_snapshots':sum(x['spend'] for x in jobs if x['spend'] is not None),
            'resource_capture_note':'Latest resource aggregate includes all measured historical jobs—even those whose terminal rows aged out of the live status view. This is not a sum of per-shard process times. The per-job list is the union of available snapshots; its archived last-observed states need not be the ultimate terminal states.',
            'scope':'Recorded local-compute CPU seconds include profiling, failed build/trial/recovery, complete jobs and recorded active use. Short interactive checks/downloads are not metered separately. Per-process CPU/wall/RSS for model workers comes from scorer receipts. Model inference costs are separate from deployable per-report queries.'}
    if assets is not None:
        actual['asset_payload_bytes']={name:(assets/name).stat().st_size for name in
                                       ('qwen.gguf','test.parquet','validation.parquet')}
    if (art/'scored/predictions.parquet').exists():
        cols='panel status n_input n_prefill n_output failed_attempts wall_s'.split()
        pred=art/'scored/predictions.parquet'
        available=pq.ParquetFile(pred).schema_arrow.names
        calls=pq.read_table(pred,columns=[c for c in cols if c in available]).to_pylist()
        receipts=json.loads((art/'scored/receipts.json').read_text())
        result={}
        for panelx in ('E','F'):
            q=[r for r in calls if r['panel']==panelx]
            rj=[r for r in receipts if r['panel']==panelx]
            failed=sum(r['status']!='ok' for r in q)
            result[panelx]={'calls':len(q),'terminal_failed':failed,'scored_ok':len(q)-failed,
                'failed_attempts':sum(len(r['failed_attempts']) for r in q),
                'input_tokens':sum(r.get('n_input') or 0 for r in q),'prefill_tokens':sum(r.get('n_prefill') or 0 for r in q),
                'output_tokens':sum(r.get('n_output') or 0 for r in q),'total_cpu_s':sum(r['cpu_s'] for r in rj),
                'max_worker_wall_s':max(r['wall_s'] for r in rj),'sum_worker_wall_s':sum(r['wall_s'] for r in rj),
                'peak_worker_RSS_MiB':max(r['peak_rss_mib'] for r in rj),
                'response_wall_p50_p95_max_s':(np.quantile([r['wall_s'] for r in q if r.get('wall_s') is not None],
                                                        [.5,.95,1]).tolist() if len(q)>failed else None)}
        actual['real_generation']=result
        actual['real_model_shards']=[{k:r[k] for k in ('panel','part','cpu_s','wall_s','peak_rss_mib','cpu_affinity')}|
                                     {'cases':len(r['cases']),'computed_cases':len(r['computed'])}
                                     for r in receipts]
        if raw_inference is not None:
            ends=[]; starts=[]
            for row in receipts:
                i,n=map(int,row['part'].split('/'))
                f=raw_inference/row['panel']/row['fingerprint']/f'job-{i:03d}-of-{n:03d}.json'
                t=f.stat().st_mtime
                ends.append(t)
                starts.append(t-row['wall_s'])
            actual['real_generation_project_wall_s']=max(ends)-min(starts)
            actual['real_generation_project_wall_scope']='Earliest worker entry (receipt mtime minus measured process wall clock) to last atomic original receipt; excludes scheduler queue before workers enter.'
    out.parent.mkdir(parents=True,exist_ok=True)
    atomic_json(out,actual)


def main():
    p=argparse.ArgumentParser(__doc__)
    p.add_argument('--artifacts',type=Path,required=True)
    p.add_argument('--resource-snapshot',type=Path,required=True,nargs='+',dest='resource_snapshots')
    p.add_argument('--assets',type=Path)
    p.add_argument('--raw-inference',type=Path)
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    run(a.artifacts,a.resource_snapshots,a.out,a.assets,a.raw_inference)


if __name__=='__main__':
    main()
