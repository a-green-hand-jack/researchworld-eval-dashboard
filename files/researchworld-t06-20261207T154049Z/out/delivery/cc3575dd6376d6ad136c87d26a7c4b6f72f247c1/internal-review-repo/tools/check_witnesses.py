"""Refit best primary witnesses with an independent score equation.

The released loader is used only to resolve stable, curated row positions;
BT, certificates, adjudicators, and producer refits are not imported.
"""
import argparse
import gzip
import json
import sys
from pathlib import Path
import hashlib

import numpy as np
from scipy.optimize import root
from scipy.special import expit


def digest(items):
    data = json.dumps(items, sort_keys=True, ensure_ascii=True, separators=(',', ':')).encode()
    return hashlib.sha256(data).hexdigest()


def check(repo, data):
    sys.path.insert(0, str(repo/'analysis'))
    from boards import load
    panels, _ = load(data)
    out = repo/'analysis/results/production'
    headline = json.loads((out/'headline.json').read_text())
    for b in headline['five_boards']:
        label = b['board']; panel = panels[label]; rows = panel.rows
        lo = b['radius']['L']; wit = b['radius']['best_witness']
        rd = out/'configs'/f'{label}_r1'
        with gzip.open(rd/'budgets.jsonl.gz','rt') as fh:
            cases = [json.loads(x) for x in fh]
        candidates = [x for x in cases if x['target'][1]==wit['challenger'] and x['cap']==wit['cap']]
        assert len(candidates)==1
        record = candidates[0]['arms'][wit['arm']]
        edits = record['edits']
        assert len({pos for pos,_ in edits}) == len(edits) == wit['spent'] == record['spent'] <= wit['cap']
        assert all(0<=pos<len(rows) and value in (0,2) and rows[pos].y2!=value for pos,value in edits)
        assert digest(sorted((rows[pos].id,value) for pos,value in edits)) == wit['edit_ids_sha256']
        leader, challenger = candidates[0]['target']
        if label == 'arena':
            assert lo==wit['spent']==6
            assert all({rows[pos].a,rows[pos].b}=={leader,challenger} for pos,_ in edits)
        ids = {x:i for i,x in enumerate(panel.roster)}
        edge = sorted({(r.a,r.b) for r in rows})
        idx = {pair:i for i,pair in enumerate(edge)}
        X = np.eye(len(ids))[[ids[a] for a,b in edge]] - np.eye(len(ids))[[ids[b] for a,b in edge]]
        ep = [idx[r.a,r.b] for r in rows]
        w = np.bincount(ep, weights=[r.y2/2 for r in rows]); n = np.bincount(ep)
        for pos,val in edits:
            w[ep[pos]] += (val-rows[pos].y2)/2
        def g(t):
            return X.T @ (n*expit(X@t)-w)+t
        def H(t):
            z = X@t
            return X.T @ ((n*expit(z)*expit(-z))[:,None]*X)+np.eye(len(ids))
        fit = root(g,np.zeros(len(ids)),jac=H,tol=1e-11)
        residual = np.linalg.norm(g(fit.x))
        gap = fit.x[ids[leader]] - fit.x[ids[challenger]]
        assert residual < 1e-8 and gap < -np.sqrt(2)*residual-1e-9
        assert abs(gap-record['actual_gap']) < 1e-8
        print(label, leader, challenger, len(edits), 'gap', f'{gap:.12g}', 'residual', f'{residual:.5g}')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('repo',type=Path); p.add_argument('data',type=Path)
    a = p.parse_args()
    check(a.repo,a.data)
