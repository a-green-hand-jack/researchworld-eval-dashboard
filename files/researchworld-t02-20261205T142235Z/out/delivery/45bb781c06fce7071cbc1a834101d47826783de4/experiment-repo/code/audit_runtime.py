"""Summarize resource use from measured logs and saved bundles, not allocations."""
import argparse
import json
from pathlib import Path
import statistics

from run import read


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--traces', type=Path, required=True)
    p.add_argument('--logs', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    jobs, waves = [], {}
    for f in sorted(a.logs.glob('*.jsonl')):
        lines = [json.loads(line) for line in f.read_text().splitlines() if line.strip()]
        if not lines:
            jobs.append({'log':f.name,'record':'empty stdout; see resource log for setup failure'})
            continue
        assert lines[0].get('wave'), f
        job = dict(lines[0])
        job['log'] = f.name
        job['finished_bundles'] = len([v for v in lines if 'block' in v])
        job['cpu_seconds_workers_logged'] = sum(v.get('worker_cpu_seconds',0.) for v in lines)
        if lines[-1].get('exit') == 'success':
            job['elapsed_seconds_runner'] = lines[-1]['wall_seconds']
            job['record'] = 'success'
        else:
            job['record'] = 'partial stdout; elapsed not recorded'
        jobs.append(job)
    for root in sorted(a.traces.iterdir()):
        if not root.is_dir():
            continue
        bb = [read(f) for f in sorted(root.glob('*.json.gz'))]
        if not bb:
            continue
        arms = {}
        for z in bb:
            for arm,d in z['arms'].items():
                arms.setdefault(arm,[]).append(d)
        waves[root.name] = {'blocks':len(bb),'paths':sum(map(len,arms.values())),
            'worker_cpu_seconds':sum(z['worker_cpu_seconds'] for z in bb),
            'worker_wall_seconds_sum':sum(z['worker_wall_seconds'] for z in bb),
            'by_arm':{arm: {'paths':len(q),'median_elapsed_seconds':statistics.median(d['wall_seconds'] for d in q),
                            'median_cpu_seconds':statistics.median(d['cpu_seconds'] for d in q),
                            'numeric_failures':sum(d['first_nonfinite_evaluation'] is not None for d in q),
                            'parameters':q[0]['model_parameters']} for arm,q in arms.items()}}
    output = {'runner_jobs':jobs,'saved_wave_totals':waves,'saved_worker_cpu_hours':sum(
        v['worker_cpu_seconds'] for v in waves.values())/3600,
              'note':'Worker CPU excludes driver/startup/encoding after bundle timestamp; summed worker wall time is not elapsed wall time. Runner elapsed excludes job scheduling and CLI import. Sums include measured calibration/technical replay where delivered, separately named.'}
    a.out.write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')


if __name__ == '__main__':
    main()
