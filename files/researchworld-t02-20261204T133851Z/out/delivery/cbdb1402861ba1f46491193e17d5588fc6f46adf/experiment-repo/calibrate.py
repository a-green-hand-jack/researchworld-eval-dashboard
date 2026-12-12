#!/usr/bin/env python3
"""Apply the recorded pilot rule; never inspects confirmation data."""
import argparse
from pathlib import Path

from analyze import annotate_csv, clocks, csvsave, jsonread
from train import atomic_json


def select(config, raw, output):
    rows = []
    for c in jsonread(config/'pilot.json'):
        case = dict(c,study='pilot')
        r = raw/case['id']
        assert (r/'complete.json').exists()
        trace = annotate_csv(r/'trace.csv',case)
        for k in ('fit','held','unseen'):
            trace[k+'_acc'] = trace[k+'_correct']/trace[k+'_n']
        row = clocks(trace,('pilot',99,95,50,'held'))
        row.update(candidate=case['candidate'],lr=case['lr'],decay=case['decay'],
                   qualifies=int(row['state']=='delayed'))
        rows.append(row)
    matches = [k for k in range(1,5) if sum(r['qualifies'] for r in rows if r['candidate']==k)>=2]
    csvsave(output/'pilot_summary.csv',rows)
    atomic_json(output/'pilot_selection.json',dict(selected=matches[0] if matches else None,
                                                   qualifying_candidates=matches))


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,default=Path('configs'))
    p.add_argument('--raw',type=Path,default=Path('results/pilot'))
    p.add_argument('--output',type=Path,default=Path('results'))
    a = p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    select(a.config,a.raw,a.output)
