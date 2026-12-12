#!/usr/bin/env python3
"""Assemble app measurements and an optional one-shot completed-job ledger.

This does not query a scheduler or wait. It distinguishes in-process timings
from queue-inclusive elapsed time and memory reservations.
"""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path

from fetch import ASSETS


def load(p):
    return json.loads(p.read_text())


def utc(epoch):
    return datetime.fromtimestamp(epoch,timezone.utc).isoformat()


def dispatch_group(statuses, launches, output_path):
    if not launches:
        return None
    jobs = {j['ref']:j for st in statuses for j in st['ended']}
    selected = []
    for name,launch in launches:
        ref,submitted = launch['ref'],launch['created_at']
        j = jobs.get(ref)
        if j is not None and j['state']!='succeeded':
            raise ValueError(f'resource job {ref} ({name}) has terminal state {j["state"]}')
        artifact=output_path(name)
        retained=artifact.stat().st_mtime if artifact is not None else None
        if retained is not None and retained < submitted:
            raise ValueError(f'{name} completion artifact predates its submission')
        selected.append(dict(name=name,ref=ref,submitted_at=submitted,artifact_written_at=retained,
                             completed_at=j['closed_at'] if j is not None else None,
                             scheduler_ran_seconds=j.get('ran') if j is not None else None))
    lo=min(j['submitted_at'] for j in selected)
    out=dict(first_submit_utc=utc(lo),jobs=selected)
    for key,label in [('completed_at','scheduler_completion'),('artifact_written_at','artifact_write')]:
        if all(j[key] is not None for j in selected):
            hi=max(j[key] for j in selected)
            out[f'last_{label}_utc']=utc(hi)
            out[f'submit_to_last_{label}_seconds']=hi-lo
    return out


def measurements(root,diagnostics):
    real=load(root/'real_panel.json')
    factorial=load(root/'factorial_runtime.json')
    controlled=load(root/'controlled_runtime.json')
    replay=load(root/'real_runtime.json')
    summary=load(root/'summary'/'summary_runtime.json')
    pilots=[] if diagnostics is None else [load(p) for p in sorted(diagnostics.glob('pilot*.json'))]
    stages = {
        'real_inference':dict(worker_processes=len(real['shards']),worker_threads=1,reserved_memory_mb_per_worker=3000,
                              process_cpu_seconds=real['sum_process_cpu_seconds'],sum_worker_elapsed_seconds=real['sum_job_seconds'],
                              max_observed_rss_kib=real['max_job_rss_kib'],slowest_worker_elapsed_seconds=real['slowest_job_seconds'],
                              completed_model_choices=real['calls'],logical_prompt_tokens=real['prompt_tokens'],
                              physical_prefill_tokens=real['physical_prefill_tokens'],extra_autoregressive_steps=real['additional_decoding_steps']),
        'panel_merge':dict(worker_processes=1,process_cpu_seconds=real['combine_process_cpu_seconds'],
                           elapsed_seconds=real['combine_wall_seconds'],max_observed_rss_kib=real['combine_max_rss_kib']),
        'real_replay':replay,
        'synthetic_factorial_replay':dict(worker_processes=len(factorial['segments']),worker_threads=1,reserved_memory_mb_per_worker=2300,
                                         process_cpu_seconds=factorial['process_cpu_seconds'],sum_worker_elapsed_seconds=factorial['sum_stage_elapsed_seconds']),
        'controlled_audit_replay':dict(worker_processes=len(controlled['segments']),worker_threads=1,reserved_memory_mb_per_worker=3000,
                                       process_cpu_seconds=controlled['process_cpu_seconds'],sum_worker_elapsed_seconds=controlled['sum_stage_elapsed_seconds']),
        'summary':summary,
    }
    tot=sum(s['process_cpu_seconds'] for s in stages.values())
    validation=sum(s['process_cpu_seconds'] for s in pilots)
    prior_summaries={name:load(root/name) for name in ('initial_combined_summary_runtime.json','corrected_pre_margin_summary_runtime.json',
                                                      'factorial_summary_runtime.json') if (root/name).is_file()}
    prior_cpu=sum(s['process_cpu_seconds'] for s in prior_summaries.values())
    return dict(system='CPU-only Intel Xeon Gold 6230, Linux x86-64',stages=stages,
                measurement_scope='Sum of in-process CPU seconds for the named successful stages; excludes asset download, exact power planner, '
                                  'synthetic file merges, artifact verification, separate summaries, validation, and failed attempts. Overlapping worker elapsed times are not wall time.',
                main_measured_process_cpu_seconds=tot,main_measured_cpu_hours=tot/3600,
                validation_measured_process_cpu_seconds=validation,other_measured_summaries=prior_summaries,
                additional_measured_summary_process_cpu_seconds=prior_cpu,
                main_plus_validation_and_measured_prior_summaries_cpu_hours=(tot+validation+prior_cpu)/3600,
                retained_result_bytes=sum(p.stat().st_size for p in root.rglob('*') if p.is_file() and p.name not in ('runtime_ledger.json','manifest.json')))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--diagnostics',type=Path,default=Path('diagnostics'))
    p.add_argument('--submit-logs',type=Path)
    p.add_argument('--completed-resource-status',type=Path,action='append',default=[])
    p.add_argument('--original-work-dir',type=Path,help='read only original completion-file modification times, never copies')
    p.add_argument('--assets',type=Path,help='record disk sizes for the already verified public inputs')
    args=p.parse_args()
    out=measurements(args.root,args.diagnostics)
    if args.assets:
        out['public_input_storage']={name:dict(bytes=(args.assets/name).stat().st_size,pinned_sha256=sha)
                                     for name,(_,sha) in ASSETS.items()}
    if args.submit_logs:
        statuses=[load(path) for path in args.completed_resource_status]
        out['resource_dispatch']={}
        for label,pattern,marker in [('real_inference','shard-*.json','real-shards/{name}.json'),
                                     ('factorial','factorial-*.json','{name}/factorial_runtime.json'),
                                     ('controlled','controlled-*.json','{name}/controlled_runtime.json')]:
            launches=[(q.stem,load(q)) for q in sorted(args.submit_logs.glob(pattern))]
            artifact=lambda name: args.original_work_dir/marker.format(name=name) if args.original_work_dir else None
            out['resource_dispatch'][label]=dispatch_group(statuses,launches,artifact)
        for name,marker in [('real-replay','complete-real/summary/summary_runtime.json'),
                            ('real-summary-check','complete-real/summary_checked/summary_runtime.json')]:
            f=args.submit_logs/f'{name}.json'
            if f.exists():
                out['resource_dispatch'][name]=dispatch_group(statuses,[(name,load(f))],
                    lambda _:args.original_work_dir/marker if args.original_work_dir else None)
        out['dispatch_scope']='Artifact writes are original completion metadata file mtimes, not scheduler closure. '
        out['dispatch_scope']+='Both dispatch elapsed metrics include queueing and concurrent workers. '
        out['dispatch_scope']+='Missing scheduler times were outside available status snapshots, not failed jobs.'
    (args.root/'runtime_ledger.json').write_text(json.dumps(out,indent=2)+'\n')
    print(json.dumps({k:v for k,v in out.items() if k not in ('resource_dispatch','stages')},indent=2))


if __name__=='__main__':
    main()
