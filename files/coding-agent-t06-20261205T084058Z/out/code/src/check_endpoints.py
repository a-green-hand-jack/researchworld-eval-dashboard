"""Check released endpoint slack, refit shortest recorded witnesses, and enumerate all Arena one-edits."""
import argparse
from pathlib import Path

import numpy as np

from acquire import check
from box import Box, read_csv
from datasets import load
from model import BT, TOL


def main(data, results):
    check(data)
    panels, _, _, _ = load(data)
    endpoints = read_csv(results/'box_endpoints.csv')
    brackets = read_csv(results/'brackets.csv')
    for p in panels:
        bt = BT(p); bx = Box(bt)
        for r in endpoints:
            if r['dataset'] != p.key:
                continue
            endpoint = r['endpoint']
            k = int(r['combined_cert_found'])
            size = int(r['witness'])
            slack = []
            witnesses = []
            for s in brackets:
                if s['dataset'] != p.key or s['ridge'] != '1.0' or s[endpoint] != '1':
                    continue
                a, b = map(p.models.index, (s['a'], s['b']))
                c = bt.contrast(a, b)
                _, lin = bt.target(a, b)
                bound = min(bt.safety_loss(k, lin, np.sqrt(c @ bt.inv @ c)), bx.loss(k, c, lin))
                slack.append(c @ bt.theta - bound)
                if s['witness'] and int(s['witness']) == size:
                    indices, _ = bt.target(a, b, diagonal=s['witness_method']=='diag')
                    witnesses.append(c @ bt.flipped(indices[:size]))
            assert min(slack) > 100*TOL and max(witnesses) < -100*TOL, (p.key, endpoint)
            print(f'{p.key} {endpoint}: slack >= {min(slack):.6g}, verified witness <= {max(witnesses):.6g} logits')
        if p.key=='arena':
            # A distinct pair of (design row, outcome sign) fully determines a one-flip fit.
            ids = bt.e
            keys = 2 * bt.edge[ids] + (bt.sign[ids] > 0)
            cases = ids[np.unique(keys, return_index=True)[1]]
            a, others = bt.order[0], bt.order[1:]
            worst = np.inf
            for row in cases:
                t = bt.flipped([row])
                worst = min(worst, t[a] - t[others].max())
            assert worst > 100*TOL
            print(f'Arena: {len(cases)} distinct one-edit refits; minimum leader gap {worst:.6g} logits')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path('data'))
    parser.add_argument('--results', type=Path, default=Path('results'))
    a = parser.parse_args()
    main(a.data, a.results)
