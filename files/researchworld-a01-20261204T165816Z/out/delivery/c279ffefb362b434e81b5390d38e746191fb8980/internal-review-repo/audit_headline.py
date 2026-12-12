"""Reviewer checks for the published-score cap 10/60 results; no solver imports.

Usage: python audit_headline.py /path/to/downloaded-inputs /path/to/results
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

SCALE = 10**9
RULES = ('mean', 'median', 'borda')
OLL_TASKS = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']


def totals(matrix):
    n, m = matrix.shape
    s = np.sort(matrix, axis=1)
    return np.stack([matrix.sum(axis=1), s[:, (m-1)//2] + s[:, m//2],
                     (2 * rankdata(matrix, axis=0, method='average') - 2).sum(axis=1).astype(int)])


def capacity(x, c):
    return np.minimum(SCALE, x + (SCALE // 100) * c)


def audit(board, ids, x, results):
    n, m = x.shape
    base = totals(x)
    common = np.all(base < base.max(axis=1)[:, None], axis=0)
    assert common.sum() == {'helm': 77, 'oll': 4572}[board]
    cases = pd.read_parquet(results / f'{board}_cases.parquet')
    cases = cases.query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
    observed = {}
    for cap in [10, 60]:
        h = capacity(x, cap)
        p = cases[cases.cap.eq(cap)]
        ref = p.pivot(index='entry', columns='rule', values='k').loc[ids, list(RULES)].to_numpy().T
        np.testing.assert_array_equal(np.all(ref != 0, axis=0), common)
        if board == 'helm':
            # Independent count equations for all nonwinning mean/median targets.
            by_breadth = x.sum(axis=1)[:, None] + np.cumsum(np.sort(h-x, axis=1)[:, ::-1], axis=1)
            success = by_breadth >= base[0].max()
            mean_cost = np.where(success.any(axis=1), 1 + success.argmax(axis=1), -1)
            threshold = base[1].max() // 2
            deficit = (m+1)//2 - (x >= threshold).sum(axis=1)
            med_cost = np.where((h >= threshold).sum(axis=1) >= (m+1)//2, deficit, -1)
            np.testing.assert_array_equal(np.stack([mean_cost, med_cost])[:, common], ref[:2, common])
            for row in p[p.rule.eq('borda')].itertuples():
                i = ids.index(row.entry)
                y = x.copy()
                mask = np.array([bool(int(row.witness_mask) & (1 << j)) for j in range(m)])
                if row.k == -1:
                    mask[:] = True
                else:
                    assert mask.sum() == row.k
                y[i, mask] = h[i, mask]
                b = totals(y)[2]
                assert bool(b[i] >= b.max()) == (row.k >= 0)
        else:
            # Full subset enumeration of the two cardinal rules, with independent array recomputation.
            lowest = np.full((2, n), -1, dtype=int)
            probs = np.zeros((2, n))
            for k in range(m+1):
                successes = []
                for js in itertools.combinations(range(m), k):
                    y = x.copy()
                    y[:, js] = h[:, js]
                    s = np.sort(y, axis=1)
                    success = np.stack([y.sum(axis=1) >= base[0].max(), s[:, 2] + s[:, 3] >= base[1].max()])
                    successes.append(success)
                    lowest[(lowest == -1) & success] = k
                if k == 2:
                    probs = np.mean(successes, axis=0)
            np.testing.assert_array_equal(lowest[:, common], ref[:2, common])
            if cap == 10:
                expected = pd.read_parquet(results / 'control.parquet')
                expected = expected.query("board == 'oll' and cap == 10 and cohort == 'all' and budget == 2").set_index('rule')
                actual = probs[:, common].mean(axis=1)
                np.testing.assert_allclose(actual, expected.loc[['mean', 'median'], 'uniform'])
                print('OLL 10-point mean/median exact uniform at two tasks:', actual)
            # Re-rank the full field on every support for a fixed spread of reevaluated entries,
            # including the paper's illustrative OLL entry, without screening any rival.
            example = ids.index('mistralai_Mistral-Large-Instruct-2411_float16')
            for i in [example, *np.argsort(-base[0], kind='stable')[[0, 5, 20, 50, 100, 400, 800, n-1]]]:
                found = -1
                for k in range(m+1):
                    for js in itertools.combinations(range(m), k):
                        y = x.copy()
                        y[i, js] = h[i, js]
                        b = totals(y)[2]
                        if b[i] >= b.max():
                            found = k
                            break
                    if found >= 0:
                        break
                assert found == ref[2, i]
        observed[cap] = ref[:, common]
        print(board, cap, 'narrow:', ((ref[:, common] > 0) & (ref[:, common] <= m//3)).sum(axis=1),
              'full:', (ref[:, common] >= 0).sum(axis=1))
    a, b = observed[10][:2], observed[60][:2]
    finite = (a >= 0).all(axis=0) & (b >= 0).all(axis=0)
    reversal = (finite & (a[1] < a[0]) & (b[0] < b[1])).sum()
    assert reversal == {'helm': 23, 'oll': 48}[board]
    print(board, 'common:', common.sum(), 'finite reversals:', reversal)
    if board == 'helm':
        # Recompute the reported fixed-k Monte Carlo control from explicit saturated profiles.
        rng = np.random.default_rng(47011)
        orders = np.argsort(rng.random((2048, m)), axis=1)
        h = capacity(x, 10)
        sample = []
        for order in orders:
            y = x[common].copy()
            js = order[:19]
            y[:, js] = h[common][:, js]
            sample.append((np.median(y, axis=1) * 2 >= base[1].max()).mean())
        mean = np.mean(sample)
        radius = np.sqrt(2 * np.var(sample, ddof=1) * np.log(80)/2048) + 7 * np.log(80)/(3*2047)
        ctrl = pd.read_parquet(results / 'control.parquet').query("board == 'helm' and cap == 10 and rule == 'median' and cohort == 'all' and budget == 19").iloc[0]
        np.testing.assert_allclose([mean, mean-radius, mean+radius], [ctrl.uniform, ctrl.uniform_low, ctrl.uniform_high])
        print('HELM 10-point median uniform:', mean, mean-radius, mean+radius)


def main(data, results):
    helm = json.loads((data/'helm-acc.json').read_text())['rows']
    ids = [r[0]['value'] for r in helm]
    x = np.rint(SCALE * np.array([[p['value'] for p in r[2:]] for r in helm])).astype(np.int64)
    audit('helm', ids, x, results)
    oll = pd.read_parquet(data/'oll.parquet')
    oll = oll[~oll.Flagged & oll[OLL_TASKS].notna().all(axis=1)]
    x = np.rint(oll[OLL_TASKS].to_numpy() * (SCALE // 100)).astype(np.int64)
    audit('oll', oll.eval_name.tolist(), x, results)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
