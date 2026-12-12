"""Exploratory edge-box certificate; validates, rather than trusts, a proposal."""
import argparse
from collections import defaultdict
from pathlib import Path
import csv
import json
import resource
import time

import numpy as np
from scipy.special import expit

from acquire import check
from datasets import load
from model import BT, TOL, targets, budget
from run import FRACS, write_csv


def read_csv(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


class Box:
    def __init__(self, bt):
        self.bt = bt
        self.P = bt.X @ bt.inv @ bt.X.T
        self.z = bt.X @ bt.theta
        self.p = expit(self.z)
        self.d = self.p * expit(-self.z)
        i = bt.e
        # Coalesce identical edit vectors before sorting scores.
        f, counts = np.unique(2 * bt.edge[i] + (bt.sign[i] == 1.), return_counts=True)
        P = self.P[:, f // 2] * np.where(f % 2, 1., -1.)
        self.groups = []
        for direction in (P, -P):
            ix = np.argsort(-direction, axis=1, kind='stable')
            values = np.maximum(0., np.take_along_axis(direction, ix, axis=1))
            size = counts[ix]
            pos = np.cumsum(size, axis=1)
            cum = np.cumsum(values * size, axis=1)
            self.groups.append((values, size, pos, cum))
        self.cache = {}

    def linear_edge_max(self, k):
        vs = []
        ii = np.arange(len(self.z))
        for values, size, pos, cum in self.groups:
            jj = np.sum(pos < k, axis=1)
            trim = pos[ii, jj] - k
            assert np.all(trim >= 0) and np.all(trim <= size[ii, jj])
            vs.append(cum[ii, jj] - values[ii, jj] * trim)
        return np.maximum(*vs)

    def rem(self, u):
        return self.bt.n * ((expit(self.z + u) - self.p) - self.d * u)

    def residual_interval(self, r):
        a, b = self.rem(-r), self.rem(r)
        stationary = np.where(2 * np.abs(self.z) <= r, self.rem(-2 * self.z), 0.)
        low = np.minimum.reduce([a, b, stationary, np.zeros_like(a)])
        high = np.maximum.reduce([a, b, stationary, np.zeros_like(a)])
        return low, high

    def box(self, k):
        if k in self.cache:
            return self.cache[k]
        v = self.linear_edge_max(k)
        r = 1.05 * v + 1e-7
        Pabs = np.abs(self.P)
        result = None
        for _ in range(40):
            if np.max(r) > 2.:  # proposal cap only; not a statement about possible displacements
                break
            lower, upper = self.residual_interval(r)
            mid = (upper + lower) / 2.
            half = (upper - lower) / 2.
            nxt = v + np.abs(self.P @ mid) + Pabs @ half
            if np.all(r > nxt + 1e-10):
                result = lower, upper
                break
            r = np.maximum(r, 1.05 * nxt + 1e-7)
        self.cache[k] = result
        return result

    def loss(self, k, c, linear_prefix):
        interval = self.box(k)
        if interval is None:
            return np.inf
        a, b = interval
        w = self.bt.X @ (self.bt.inv @ c)
        return linear_prefix[min(k, len(linear_prefix) - 1)] + np.maximum(w * a, w * b).sum()


def run(args):
    begin = time.perf_counter()
    check(args.data)
    panels, _, _, _ = load(args.data)
    au = {(r['dataset'], r['a'], r['b'], float(r['fraction'])): r
          for r in read_csv(args.out / 'audit.csv') if r['ridge'] == '1.0'}
    br = defaultdict(list)
    for r in read_csv(args.out / 'brackets.csv'):
        if r['ridge'] == '1.0':
            br[r['dataset']].append(r)
    details, ends = [], []
    timings = {}
    for p in panels:
        start = time.perf_counter()
        bt = BT(p); box = Box(bt)
        sup = {}
        for (a, b), (leader, adj) in targets(bt).items():
            c = bt.contrast(a, b); gap = c @ bt.theta
            _, lin = bt.target(a, b)
            an, bn = p.models[a], p.models[b]
            sup[an, bn] = c, lin, gap
            for f in FRACS:
                src = au[p.key, an, bn, f]
                k = int(src['k'])
                bound = gap - box.loss(k, c, lin)
                assert bound <= min(float(src['margin_full']), float(src['margin_diag'])) + TOL
                details.append(dict(dataset=p.key, a=an, b=bn, leader=int(leader), adjacent=int(adj),
                                    fraction=f, k=k, scalar_cert=src['cert'],
                                    box_exists=int(np.isfinite(bound)), box_lower=bound,
                                    box_cert=int(bound > TOL)))
        for endpoint in ('leader', 'adjacent'):
            part = [r for r in br[p.key] if r[endpoint] == '1']
            ks = [int(r['witness']) for r in part if r['witness']]
            scalar = min(int(r['cert_max']) for r in part)
            lo = scalar  # retain the original valid certificate as an option
            upper = min(ks) if ks else None
            hi = upper if upper is not None else budget(FRACS[-1], len(p.y), len(bt.e)) + 1
            evals = 0
            while hi - lo > 1:
                k = (lo + hi) // 2
                evals += 1
                if all(gap - box.loss(k, c, lin) > TOL
                       for r in part for c, lin, gap in [sup[r['a'], r['b']]]):
                    lo = k
                else:
                    hi = k
            ends.append(dict(dataset=p.key, endpoint=endpoint, n_rows=len(p.y), n_eligible=len(bt.e),
                             scalar_cert_max=scalar, combined_cert_found=lo,
                             witness=upper, searches=evals))
        timings[p.key] = round(time.perf_counter() - start, 3)
    write_csv(args.out / 'box_audit.csv', details)
    write_csv(args.out / 'box_endpoints.csv', ends)
    res = dict(elapsed_s=round(time.perf_counter() - begin, 3), work_s=timings,
               cpu_user_s=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
               cpu_system_s=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
               maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    (args.out / 'box_resources.json').write_text(json.dumps(res, indent=2) + '\n')
    print(json.dumps(res, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=Path('data'))
    p.add_argument('--out', type=Path, default=Path('results'))
    run(p.parse_args())
