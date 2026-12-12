#!/usr/bin/env python3
"""Exploratory longer held-out attainment criterion on the locked p=31 H prefix."""
import argparse
import json
from pathlib import Path

import pandas as pd

from analyze import clocks, csvsave, focal_contrasts, summarize


def analyze(results, configs):
    variant = ('held95_streak21',99,95,25,'held')
    original = pd.read_csv(results/'main'/'trace.csv.gz',float_precision='round_trip')
    cases = json.loads((configs/'main.json').read_text())
    meta = [json.loads(x) for x in (results/'main'/'runs.jsonl').read_text().splitlines()]
    complete = {x['requested']['id'] for x in meta if x['status']=='complete'}
    df = pd.DataFrame(clocks(t,variant,held_streak=21) for rid,t in original.groupby('id') if rid in complete)
    desc = summarize(df,cases)
    contrasts,ec,trans,matching = focal_contrasts(df,pd.DataFrame(),24)
    # These are sensitivity estimates, not new P1 or P2 gates.
    out = results/'main_persistence'
    out.mkdir(parents=True,exist_ok=True)
    csvsave(out/'events.csv',df)
    csvsave(out/'states.csv',desc)
    csvsave(out/'contrasts.csv',[x for x in contrasts if x['comparison'] not in ('P1','P2')])
    csvsave(out/'case_effects.csv',[x for x in ec if x['comparison'] not in ('P1','P2')])
    csvsave(out/'transitions.csv',trans)
    note = dict(variant=variant[0],held_required_evaluations=21,fit_required_evaluations=3,
                held_span_updates=500,horizon=20000,cap=19500,matched_blocks=matching,
                scope='Exploratory p31 main; no new training or change to locked analysis')
    (out/'analysis.json').write_text(json.dumps(note,indent=2)+'\n')


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--results',type=Path,default=Path('results'))
    p.add_argument('--config',type=Path,default=Path('configs'))
    a = p.parse_args()
    analyze(a.results,a.config)
