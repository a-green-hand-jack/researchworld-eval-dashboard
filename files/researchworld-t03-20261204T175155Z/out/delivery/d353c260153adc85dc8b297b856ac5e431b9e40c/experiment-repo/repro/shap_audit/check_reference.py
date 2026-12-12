"""Independent full-mask validation of the reference paths on fixed real cases."""
from __future__ import annotations

import argparse
import itertools
import json
import time
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from .data import SOURCES, classifier, prepare
from .game import ForestReference, brute_reference, exact_network_pairs
from .run import MODELS


def check(raw, dataset, model_name):
    t0 = time.process_time()
    p = prepare(raw, dataset)
    tr, te, g = p['tr'], p['te'], p['group']
    model = classifier(model_name).fit(tr, p['y_fit'])
    if model_name == 'mlp':
        model.coefs_ = [v.astype(np.float64) for v in model.coefs_]
        model.intercepts_ = [v.astype(np.float64) for v in model.intercepts_]
        tr, te = tr.astype(np.float64), te.astype(np.float64)
    d = len(p['feature'])
    # Use the first two audit cases and deterministic background prefix. German
    # checks all 2^20 masks against two fixed rows to keep independent validation
    # practical; ACS and Pima check all masks against the entire primary B.
    k = 2 if dataset == 'german' else len(p['b'])
    bg = tr[p['b'][:k]]
    forest = ForestReference(model, g, d, bg) if model_name == 'forest' else None
    rows = []
    for i in p['audit'][:2]:
        x = te[i]
        direct = brute_reference(model, x, bg, g, d)
        fast = (forest.pairs(x) if forest is not None else exact_network_pairs(model, x, bg, g, d)).mean(axis=0)
        discrepancy = float(np.max(np.abs(direct - fast)))
        if discrepancy > 5e-9:
            raise AssertionError((dataset, model_name, int(p['test_id'][i]), discrepancy))
        rows.append(dict(row_id=int(p['test_id'][i]), max_discrepancy=discrepancy,
                         full_enumeration=direct.tolist(), audit_reference_algorithm=fast.tolist()))
    return dict(dataset=dataset, model=model_name, n_players=d, background_n=k,
                b_row_id=p['fit_id'][p['b'][:k]].tolist(), cases=rows,
                cpu_sec=time.process_time() - t0)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw', type=Path, required=True)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--dataset', choices=[*SOURCES, 'all'], default='all')
    args = ap.parse_args()
    rows = []
    with threadpool_limits(limits=1):
        for ds, model in itertools.product(SOURCES if args.dataset == 'all' else [args.dataset], MODELS):
            row = check(args.raw, ds, model)
            rows.append(row)
            print(ds, model, 'reference validation CPU s', row['cpu_sec'], 'max discrepancies',
                  [case['max_discrepancy'] for case in row['cases']], flush=True)
    args.out.parent.mkdir(exist_ok=True, parents=True)
    args.out.write_text(json.dumps(rows, indent=2) + '\n')


if __name__ == '__main__':
    main()
