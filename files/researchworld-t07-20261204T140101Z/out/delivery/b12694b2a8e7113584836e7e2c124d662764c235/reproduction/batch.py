"""Parallel benchmark/fold dispatch; isolated output logs and no silent failures."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import subprocess
import sys

from dataio import HELM, OPEN


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('regimes', nargs='+', choices=['publisher','name_random','row_random','lineage','sibling_absent','sibling_present'])
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--benchmark', nargs='+', choices=OPEN+HELM)
    ap.add_argument('--raw', default='data/raw')
    ap.add_argument('--design', default='work/design/inventory.json')
    ap.add_argument('--out', default='work/cases')
    ap.add_argument('--budget', type=int, choices=(16,32,64))
    ap.add_argument('--irt-steps', type=int, default=240)
    ap.add_argument('--draws', type=int, default=32)
    ap.add_argument('--primary-draws', type=int, default=256)
    ap.add_argument('--resume', action='store_true')
    args = ap.parse_args()
    root = Path(args.out)
    tasks = [(r,b,f) for r in args.regimes for b in (('legalbench', 'gsm', 'med_qa', 'mmlu', 'commonsense', 'math')
             if r == 'row_random' else ('mmlu_pro','bbh','gpqa','arc_challenge','openllm_math','musr','ifeval'))
             if not args.benchmark or b in args.benchmark for f in range(5)]
    if not tasks:
        ap.error('no benchmark in the specified regime(s)')

    def run(task):
        r,b,f = task
        target = root / r / b / f'fold{f}'
        if args.resume and (target/'fit.json').exists():
            return (task, 0, 'complete checkpoint')
        target.mkdir(parents=True, exist_ok=True)
        points = ['--raw',args.raw,'--design',args.design,'--out',args.out,'--regime',r,'--benchmark',b,'--fold',str(f),
                  '--draws',str(args.draws),'--primary-draws',str(args.primary_draws),'--irt-steps',str(args.irt_steps),'--skip-verify']
        if args.budget:
            points.extend(['--budget',str(args.budget)])
        command = [sys.executable, str(Path(__file__).with_name('run.py')), *points]
        log = target/'process.log'
        with log.open('w') as stream:
            status = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=False).returncode
        return (task, status, log.read_text().strip().splitlines()[-1])

    failed = []
    with ThreadPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(run,t) for t in tasks]
        for future in as_completed(futures):
            task, status, message = future.result()
            print(*task, status, message, flush=True)
            if status:
                failed.append(task)
    if failed:
        sys.exit(f'{len(failed)} panels failed: {failed}')


if __name__ == '__main__':
    main()
