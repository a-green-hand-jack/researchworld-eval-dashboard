"""Emit the fold-resolved publisher same-core risk diagnostics at B=32."""
import argparse
import csv
import json
from pathlib import Path

# summarize configures single-threaded numerical libraries before importing numpy.
from summarize import mechanism_rows, write_csv
from scorestats import load_panel
from dataio import OPEN
import numpy as np

METHODS = ('audit_lambda1', 'audit_joint')


def panel_mechanisms(cases, inventory, primary, aggregate):
    cases, primary, aggregate = Path(cases), Path(primary), Path(aggregate)
    inventory = json.loads(Path(inventory).read_text())
    draws = json.loads(primary.read_text())['draws']
    by_key = {}
    for bm in OPEN:
        for fold in range(5):
            p = load_panel(cases/'publisher'/bm/f'fold{fold}', bm, 'publisher', 32, inventory)
            for row in mechanism_rows([p], draws):
                if row['method'] not in METHODS:
                    continue
                key = (bm, row['method'], row['endpoint'])
                by_key.setdefault(key, []).append(dict(regime='publisher', benchmark=bm, budget=32, fold=fold,
                    power=p.design['audit_designs'][row['method']]['power'], **row))
    with aggregate.open(newline='') as f:
        locked = {(r['benchmark'],r['method'],r['endpoint']):r for r in csv.DictReader(f)
                  if r['regime']=='publisher' and r['budget']=='32' and r['method'] in METHODS and r['benchmark'] in OPEN}
    assert locked.keys()==by_key.keys()
    for key, rows in by_key.items():
        weights = [r['n_cases'] for r in rows]
        ref = locked[key]
        assert sum(weights)==int(ref['n_cases'])
        for col in ('core_bias2_pp2','exact_audit_var_pp2','empirical_var_pp2','empirical_mse_pp2'):
            if sum(weights):
                good = [r for r in rows if r['n_cases']]
                avg = np.average([r[col] for r in good], weights=[r['n_cases'] for r in good])
                np.testing.assert_allclose(avg,float(ref[col]),rtol=1.e-12,atol=1.e-12)
    return [r for rows in by_key.values() for r in rows]


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases',default='cases')
    p.add_argument('--design',default='design/inventory.json')
    p.add_argument('--summary',default='summary')
    p.add_argument('--out',default='summary/mechanism_panels.csv')
    a = p.parse_args()
    summary = Path(a.summary)
    rows = panel_mechanisms(a.cases,a.design,summary/'primary.json',summary/'mechanism.csv')
    write_csv(Path(a.out),rows)
    print(f'{len(rows)} fold × method × endpoint rows; all support-weighted risk aggregates match')
