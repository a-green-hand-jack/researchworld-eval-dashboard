"""Reproduce all analysis in one serial CPU worker and record runtime resources.

Run after fetching pinned inputs. This times analysis, tests and validations,
not dependency installation or network retrieval. The timing JSON is a hardware
measurement, not a deterministic output of the leaderboard analysis.
"""
import argparse
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

from .fetch import FILES
from .run import dump


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--inputs', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--allocated-memory-mib', type=int, help='Job reservation metadata, not a measured peak')
    a = p.parse_args()
    if a.output.exists() and any(a.output.iterdir()):
        p.error('Use an empty output directory to time a clean reproduction.')
    a.output.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env['OPENBLAS_NUM_THREADS'] = '1'
    env['OMP_NUM_THREADS'] = '1'
    rows = []
    stages = [('tests', ['-m', 'unittest', '-v', 'audit.test_exact'])]
    opts = ['--inputs', str(a.inputs), '--output', str(a.output)]
    for board in ('helm', 'openllm'):
        for mode in ('primary', 'targeting', 'sensitivity'):
            stages.append((f'{board}_{mode}', ['-m', 'audit.run', mode, board, *opts]))
        stages.append((f'{board}_independent_borda', ['-m', 'audit.validate', board, *opts]))
        stages.append((f'{board}_all_endpoints', ['-m', 'audit.validate', board, '--endpoints-only', *opts]))
    all_start = time.perf_counter()
    for stage, cmd in stages:
        before = resource.getrusage(resource.RUSAGE_CHILDREN)
        start = time.perf_counter()
        subprocess.run([sys.executable, '-u', *cmd], env=env, check=True)
        finish = resource.getrusage(resource.RUSAGE_CHILDREN)
        rows.append({'stage': stage, 'wall_seconds': round(time.perf_counter()-start, 3),
                     'cpu_seconds': round(finish.ru_utime+finish.ru_stime-before.ru_utime-before.ru_stime, 3)})
    wall = time.perf_counter()-all_start
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    parent = resource.getrusage(resource.RUSAGE_SELF)
    inputs = sum((a.inputs / name).stat().st_size for name in FILES)
    outputs = sum(f.stat().st_size for f in a.output.rglob('*') if f.is_file())
    cpu_model = None
    if Path('/proc/cpuinfo').is_file():
        cpu_model = next((ln.split(':',1)[1].strip() for ln in Path('/proc/cpuinfo').read_text().splitlines()
                          if ln.startswith('model name')), None)
    a.report.parent.mkdir(parents=True, exist_ok=True)
    dump(a.report, {'measurement': 'clean serial stages after input download, before report writing; excludes environment setup and Git storage',
                    'workers': 1, 'cpu_affinity_count': len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
                    'cpu_model': cpu_model, 'allocated_memory_mib': a.allocated_memory_mib,
                    'max_rss_child_kib_linux': child.ru_maxrss, 'max_rss_wrapper_kib_linux': parent.ru_maxrss,
                    'python_version': platform.python_version(), 'system': platform.system(), 'architecture': platform.machine(),
                    'input_bytes': inputs, 'output_bytes': outputs, 'stages': rows,
                    'wall_seconds': round(wall, 3), 'cpu_seconds': round(child.ru_utime+child.ru_stime, 3)})
    print(f'Timing report: {a.report}')


if __name__ == '__main__':
    main()
