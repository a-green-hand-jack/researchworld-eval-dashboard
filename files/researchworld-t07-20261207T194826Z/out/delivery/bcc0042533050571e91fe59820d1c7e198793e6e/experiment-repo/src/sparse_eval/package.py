"""Build verifiable per-panel archives, including the full numerical trial ledger."""
import argparse
import json
import zipfile
from pathlib import Path
from collections import Counter

import numpy as np

from .analyze import table
from .data import sha
from .run import jsondump,load_config
from .verify import iter_cells


def collect(work,out,*,archive=False):
    sp,cfg=load_config('publisher_openllm')
    out.mkdir(parents=True,exist_ok=True)
    rows=[]; attempts=[]; pack=[]; starts=[]; ends=[]
    for p in sp['benchmarks']:
        cells=[(b,f) for _,b,f in iter_cells(sp,[p])]
        for b,f in cells:
            d=work/p/b/f'fold{f}'
            a=json.loads((d/'audit.json').read_text())
            t=json.loads((d/'attempt.json').read_text())
            finish=json.loads((d/'receipt.json').read_text())
            starts.append(t['started']); ends.append(finish['ended'])
            key=dict(panel=p,benchmark=b,fold=f,n_items=a['items'],n_source=a['source_n'],n_target=a['target_n'])
            for stage,v in a['stage_times'].items():
                rows.append(dict(**key,stage=stage,cpu_s=v['cpu'],wall_s=v['wall'],max_rss_mib=None))
            total=a['total']
            rows.append(dict(**key,stage='worker_profiled_total',cpu_s=total['cpu'],wall_s=total['wall'],max_rss_mib=total['max_rss_mib']))
            attempts.append(dict(**key,attempt=finish['attempt'],status=finish['status'],attempt_wall_s=finish['ended']-t['started'],reason=''))
            for bad in d.parent.glob(f'.attempt-fold{f}-*'):
                t0=json.loads((bad/'attempt.json').read_text())
                term=bad/'failed.json'
                end=json.loads(term.read_text()) if term.is_file() else {}
                attempts.append(dict(**key,attempt=t0['attempt'],status=end.get('status','uncommitted'),
                    attempt_wall_s=(end['ended']-t0['started'] if 'ended' in end else None),reason=end.get('error','no completed receipt')))
        if not archive:
            continue
        tmp=out/(p+'.zip.tmp'); final=out/(p+'.zip')
        inv={}
        with zipfile.ZipFile(tmp,'w',allowZip64=True,compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            for b,f in cells:
                d=work/p/b/f'fold{f}'
                r=d.relative_to(work)
                for name in ('predictions.npz','audit.json','receipt.json','attempt.json'):
                    x=d/name
                    inv[str(r/name)]={'bytes':x.stat().st_size,'sha256':sha(x)}
                    z.write(x,r/name,compress_type=zipfile.ZIP_STORED if name.endswith('.npz') else zipfile.ZIP_DEFLATED)
            z.writestr(f'{p}/inventory.json',json.dumps(dict(configuration_sha256=cfg,members=inv),sort_keys=True,indent=2)+'\n')
        tmp.replace(final)
        pack.append(dict(panel=p,archive=final.name,sha256=sha(final),bytes=final.stat().st_size,n_folds=len(cells)))
    table(rows,out/'timings.csv'); table(attempts,out/'attempts.csv')
    timing={}
    for p in sp['benchmarks']:
        use=[r for r in rows if r['panel']==p]
        totals=[r for r in use if r['stage']=='worker_profiled_total']
        cold=[r for r in use if r['stage']!='worker_profiled_total' and not r['stage'].startswith('panel_replays_')]
        timing[p]=dict(profiled_cpu_h=sum(r['cpu_s'] for r in totals)/3600,
            fold_cpu_s_median=float(np.median([r['cpu_s'] for r in totals])),peak_worker_rss_mib=max(r['max_rss_mib'] for r in totals),
            source_setup_and_static_prediction_cpu_s=sum(r['cpu_s'] for r in cold),
            replay_cpu_seconds_per_bundle={str(k):sum(r['cpu_s'] for r in use if r['stage']==f'panel_replays_{k}')/sp['replays'][p][str(k)]
                for k in sp['budgets'][p]},n_folds=len(totals))
    jsondump(dict(configuration_sha256=cfg,panels=timing,total_profiled_worker_cpu_h=sum(x['profiled_cpu_h'] for x in timing.values()),
        first_attempt_start_to_last_commit_wall_s=max(ends)-min(starts),attempt_statuses=dict(Counter(r['status'] for r in attempts)),
        interpretation='Profiled single-thread worker CPU, not end-to-end LLM latency. Source setup includes fixed-panel target prediction; replay excludes it.'),out/'timing_summary.json')
    if pack:
        jsondump(dict(configuration_sha256=cfg, archives=pack),out/'archives.json')


def extract(archive,out):
    with zipfile.ZipFile(archive) as z:
        inventories=[x for x in z.namelist() if x.endswith('/inventory.json')]
        if len(inventories)!=1:
            raise ValueError('wrong inventory count')
        inv=json.loads(z.read(inventories[0]))['members']
        if len(z.namelist())!=len(inv)+1 or set(z.namelist())!=set(inv)|set(inventories):
            raise ValueError('zip inventory mismatch')
        for x,attrs in inv.items():
            rel=Path(x)
            if rel.is_absolute() or '..' in rel.parts:
                raise ValueError('unsafe path in ZIP inventory')
            p=z.extract(x,out)
            if Path(p).stat().st_size!=attrs['bytes'] or sha(p)!=attrs['sha256']:
                raise ValueError(f'bad extracted contents: {x}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--archive',action='store_true')
    p.add_argument('--extract',nargs='+',type=Path)
    a=p.parse_args()
    if a.extract:
        for path in a.extract: extract(path,a.out)
    elif a.work: collect(a.work,a.out,archive=a.archive)
    else: p.error('specify --work or --extract')

if __name__=='__main__':
    main()
