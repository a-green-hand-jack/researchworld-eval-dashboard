"""Replay the source-refitted IRT comparator with a doubled optimizer cap only.

No audit is refitted; these distinct artifacts must not replace locked cases.
The script uses target answers only at the new IRT anchors. Scores, but not
truths, are stored here; the paired reducer can join the locked evaluation rows.
"""
import argparse
import json
import os
from pathlib import Path
import resource
from time import perf_counter, process_time

import numpy as np
from threadpoolctl import threadpool_limits

from audit import impute
import baselines as bl
from archive import sha256
from data import HERE, load
from run import evaluated, fingerprint
from splits import BUDGETS, folds, outer, seed


def fit(x, tr, te, groups, benchmark, regime, rep, fold):
    start, cpu = perf_counter(), process_time()
    fs = seed(benchmark, regime, rep, fold)
    xfit = x[tr]
    inner = list(folds(groups[tr], 3, seed(fs, 'inner')))
    irt, settings, diagnostics = bl.train_irt(xfit, groups[tr], inner, BUDGETS, seed(fs, 'irt'))
    arrays = dict(rows=te.astype(np.uint16))
    for b in BUDGETS:
        items, weights, cm = bl.cluster(irt.features(), b, seed(fs, b, 'irt_anchor'), 10, True)
        assert len(set(items)) == b
        bits = x[np.ix_(te, items)]
        p, tm = irt.predict(bits, items)
        a, pi = evaluated(bits @ weights), evaluated(impute(bits, p, items))
        d = settings[b]
        arrays.update({f'b{b}_irt_anchor': a, f'b{b}_p_irt': pi,
                       f'b{b}_gp_irt': d['gp_weight']*a+(1-d['gp_weight'])*pi,
                       f'b{b}_irt_cv_blend': d['cv_weight']*a+(1-d['cv_weight'])*pi})
        d.update(items=items.tolist(), mass=weights.tolist(), cluster=cm, target_fit=tm)
    meta = dict(benchmark=benchmark, regime=regime, repeat=rep, fold=fold, seed=fs,
                max_iterations=bl.IRT_MAX_ITER, paired_primary_fit_fingerprint=fingerprint(),
                procedure_sha256=sha256(__file__), rows_train=tr.tolist(), rows_test=te.tolist(),
                budgets=settings, convergence=diagnostics, elapsed_s=perf_counter()-start,
                cpu_s=process_time()-cpu, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return meta, arrays


def run(data, out, benchmarks, regime):
    out.mkdir(parents=True, exist_ok=True)
    lock = json.loads((HERE/'data_lock.json').read_text())['files']
    bl.IRT_MAX_ITER = 320
    for b in benchmarks:
        fn = f'scores/{b}.jbl'
        assert sha256(data/fn) == lock[fn]['sha256']
        x, names = load(data, b)
        for r, rep, fold, tr, te, _, groups, *_ in outer(names, len(x), b):
            if r != regime:
                continue
            stem = f'{b}__{r}__{rep}__{fold}'
            mp, zp = out/f'{stem}.json', out/f'{stem}.npz'
            if mp.exists():
                m = json.loads(mp.read_text())
                assert m['payload_sha256'] == sha256(zp)
                assert m['paired_primary_fit_fingerprint'] == fingerprint()
                assert m['procedure_sha256'] == sha256(__file__)
                assert m['max_iterations'] == 320
                continue
            print('sensitivity start', stem, flush=True)
            m, z = fit(x, tr, te, groups, b, r, rep, fold)
            tmp = zp.with_suffix('.npz.tmp')
            with tmp.open('wb') as fh:
                np.savez_compressed(fh, **z)
            os.replace(tmp, zp)
            m['payload_sha256'] = sha256(zp)
            tmp = mp.with_suffix('.json.tmp')
            tmp.write_text(json.dumps(m, separators=(',', ':'))+'\n')
            os.replace(tmp, mp)
            print('sensitivity saved', stem, round(m['elapsed_s'], 3), 's', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--benchmarks', nargs='+', required=True)
    p.add_argument('--regime', choices=('stress', 'anonymous'), required=True)
    a = p.parse_args()
    with threadpool_limits(limits=1):
        run(a.data, a.out, a.benchmarks, a.regime)
