#!/usr/bin/env python3
"""Summarize measured CPU and elapsed per-case timings, not projected run times."""
import argparse
from collections import defaultdict
import json
from pathlib import Path

import numpy as np

from analyze import csvsave, jsonread


def summarize(output, pilot, benchmark):
    rows, status = defaultdict(list), defaultdict(int)
    for path,name in ((pilot,'pilot'),(benchmark,'bench')):
        for d in sorted(path.iterdir()):
            s,t = jsonread(d/'spec.json'),jsonread(d/'complete.json')
            if s and t:
                rows[name,s['p'],s['width']].append(t)
    for path in sorted(output.glob('*/runs.jsonl')):
        for line in path.read_text().splitlines():
            r = json.loads(line)
            spec = r['requested']
            key = (path.parent.name,spec['p'],spec['width'])
            if r['status']=='complete':
                rows[key].append(r['complete'])
            else:
                status[key] += 1  # See runs.jsonl for ineligible vs missing/failed.
    report = []
    for key in sorted(set(rows)|set(status)):
        group = rows[key]
        cpu = [i['cpu_seconds'] for i in group]
        wall = [i['wall_seconds'] for i in group]
        report.append(dict(study=key[0],p=key[1],width=key[2],n_complete=len(group),
                           n_not_complete=status[key],updates_sum=sum(i['updates'] for i in group),
                           cpu_sum_s=sum(cpu),cpu_median_s=float(np.median(cpu)) if cpu else None,
                           wall_median_s=float(np.median(wall)) if wall else None,
                           wall_min_s=min(wall) if wall else None,wall_max_s=max(wall) if wall else None))
    csvsave(output/'timings.csv',report)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--pilot',type=Path,default=Path('results/pilot'))
    p.add_argument('--benchmark',type=Path,default=Path('results/benchmark'))
    a = p.parse_args()
    summarize(a.results,a.pilot,a.benchmark)
