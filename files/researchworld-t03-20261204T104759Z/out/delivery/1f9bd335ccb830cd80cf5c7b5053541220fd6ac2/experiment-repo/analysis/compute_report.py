"""Summarize measured process costs and lifecycle records without mixing accounting units."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import json

from study import dump


def read(p):
    return json.loads(p.read_text())


def ledger(root, resource_status, md):
    source = read(resource_status)
    state = source['resources']['local-compute'] if 'resources' in source else source
    # Only evaluation jobs have local identifiers; no source-data identifiers.
    completed = [dict((k,r[k]) for k in ('ref','note','state','spend','ran','output') if k in r)
                 for r in state['ended']]
    group = defaultdict(list)
    for j in completed:
        note = j['note']
        if note.startswith('Held-out SHAP'):
            if j['ref'] in {'job-5804f0c3ae','job-592254e2cb','job-436f13d640'}:
                phase = 'test_duplicate_not_used'
            else:
                phase = 'test_canonical'
        elif note.startswith('Locked SHAP calibration only'):
            phase = 'calibration'
        elif note.startswith('Development SHAP pilot (RELSHIPP alias)'):
            phase = 'pilot_discarded_id_alignment'
        elif j['state']=='failed' and note.startswith('Development SHAP pilot'):
            phase = 'pilot_failed_preprocessing'
        elif 'development pilot with verified eligible-row/ID alignment' in note or note.startswith('Development SHAP pilot: german'):
            phase = 'pilot_canonical'
        else:
            phase = 'other'
        j['phase'] = phase
        group[phase].append(j)
    # The public status API returns only the latest ten ended jobs. Validate
    # completeness using the checked canonical result shards, not that window.
    assert all(j['state']=='succeeded' for j in group['test_canonical'])
    stats = {phase:{'jobs_in_snapshot':len(v),'lifecycle':dict(Counter(j['state'] for j in v)),
                    'charged_resource_seconds_in_snapshot':sum(j.get('spend',0.) for j in v),
                    'resource_lifetime_seconds_in_snapshot':sum(j.get('ran',0.) for j in v)} for phase,v in group.items()}
    scheduler_total = state['used']['spend']
    phases, lines = {},[]
    test_shards = {}
    for phase in ('cal','test'):
        q = [read(f) for f in sorted((root/phase).glob('*_model.json'))]
        phases[phase] = {j['cell']:j['study_run_seconds'] for j in q}
        n = sum(j['total_requests'] for j in q)
        totals = [sum(x[k] for x in phases[phase].values()) for k in ('cpu_seconds_compute_and_io','wall_seconds_compute_and_io')]
        lines.append((phase,n,*totals))
        if phase == 'test':
            for j in q:
                times = j.get('shard_timing',[j['study_run_seconds']])
                assert len(times) == j['shard_count']
                test_shards[j['cell']] = times
            assert sum(map(len,test_shards.values())) == 20
        else:
            assert len(q) == 5
    p = [read(f) for f in (root/'pilot').glob('*.json')]
    cpu_requests = sum(sum(v['cpu_ms'] for v in j['timing']) for j in p)/1000
    pilot_w = sum(j['model']['fit_seconds_including_preprocess'] for j in p)
    fit_w = sum(read(f)['model']['fit_seconds_including_preprocess'] for f in (root/'cal').glob('*_model.json'))
    dump({'cpu_model':'Intel Xeon Gold 6230','thread_count_per_worker':1,
          'scheduler_total_charged_resource_seconds':scheduler_total,
          'scheduler_snapshot_scope':'status returns at most ten ended jobs; not the complete history',
          'jobs_in_scheduler_snapshot':completed,'job_phase_accounting_in_snapshot':stats,
          'canonical_test_shard_timings':test_shards,
          'pipeline_phase_measurement':phases,'pilot_timed_requests_cpu_seconds':cpu_requests,
          'fit_phase_wall_seconds_sum':fit_w,'pilot_fit_phase_wall_seconds_sum':pilot_w},root/'compute_jobs.json')
    text = ['# Observed execution ledger','',
            'Runs used one CPU thread per worker on Intel Xeon Gold 6230 (x86_64); shards ran concurrently on a shared host. '
            'The two clocks below answer different questions. The runner measured process CPU and elapsed wall '
            'using `process_time` and `perf_counter`. The scheduler recorded lifecycle and charged resource seconds. '
            'Summed wall time across shards is **not** calendar makespan. Timings vary with host contention.','',
            '| Stage | Attribution requests | Process CPU seconds | Sum of worker wall seconds |',
            '|---|---:|---:|---:|']
    text += [f'| {k} | {n:,} | {cpu:,.2f} | {wall:,.2f} |' for k,n,cpu,wall in lines]
    text += ['',f'The calibration/test program timers include case/reference calculations, requests and output writing, '
             f'but exclude fit, fit loading, source preparation and warm-up. The five locked model fits including preprocessing took '
             f'{fit_w:.2f} wall seconds summed across fits. The canonical pilot timed sampler requests used '
             f'{cpu_requests:.2f} process CPU seconds; its six separately fitted pilot predictors took '
             f'{pilot_w:.2f} summed wall seconds. Pilot fixture/validation, timing-pair, loading, and source acquisition time '
             'are not included in these stage subtotals. Per-cell request and reference latencies are in '
             '`results/cost.csv` and `results/oracle_cost.csv`; actual fit parameters and phase totals are in '
             '`raw/{pilot,cal,test}/*_model.json` (pilot fit metadata is in `raw/pilot/*.json`).','',
             'The observed workload comprises six adopted pilots, five calibration fits/runs, and 20 canonical '
             'test shards. Per-shard runner clocks for all canonical test shards are preserved in `raw/compute_jobs.json`.','',
             '| Scheduler phase (status snapshot only) | Jobs shown | Lifecycle shown | Charged resource seconds shown |',
             '|---|---:|---|---:|']
    for phase,z in sorted(stats.items()):
        lifecycle = ', '.join(f'{n} {k}' for k,n in sorted(z['lifecycle'].items()))
        text.append(f"| `{phase}` | {z['jobs_in_snapshot']} | {lifecycle} | {z['charged_resource_seconds_in_snapshot']:,.2f} |")
    text += ['', 'The role-wide scheduler total, including jobs no longer in the status history, is '
             f"{scheduler_total:,.2f} charged resource seconds; "
             'it is not the measured process CPU total and does not include commands run interactively. '
             'Status only enumerates the latest ten ended jobs; individual charges for earlier jobs were not '
             'available from this snapshot. The table is a subset of the charged total, not a phase breakdown.','',
             'The four failed ACS pilot load jobs hit the legacy `RELP` column; the first alias-only pilot was '
             'subsequently discarded after catching misaligned reset DataFrame indices in its case IDs. '
             'All adopted ACS development fits, cohorts and timings use the corrected alignment. A launch-command '
             'timeout returned before reporting three submissions. Two duplicate German boosted shard jobs were '
             'stopped without contributing output. The boosted probability sensitivity was submitted twice '
             'with exactly the same cases, fit, masks and seeds; only the single last-written completed '
             'ledger contributes to the result and displayed latency. No other cohort or design was changed. '
             'Per-request exceptions or numerical warnings are separate from scheduler errors and are reported '
             'in `results/numerical_messages.csv` and the raw request records.','']
    md.write_text('\n'.join(text))


if __name__=='__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw',type=Path,required=True)
    ap.add_argument('--resource-status',type=Path,required=True)
    ap.add_argument('--markdown',type=Path,required=True)
    a = ap.parse_args()
    ledger(a.raw,a.resource_status,a.markdown)
