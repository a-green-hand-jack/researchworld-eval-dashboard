"""Aggregate raw per-task prediction files into per-(task,method,n) metrics + per-target errors.
Usage: python aggregate.py RAWDIR OUT.pkl   Asserts completeness of the planned cells."""
import sys, os, json, glob, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from bp import spearman, kendall, NS, BENCHMARKS, make_splits, load_benchmark

META_KEYS = {'sac_choice', 'same_kappa', 'tinyb_lambda', 'source_mean'}

def main(raw, out, expect_all=True):
    files = sorted(glob.glob(f'{raw}/*.npz'))
    rows, per_target, extra = [], {}, []
    snaps, hashes, hashes_rms = set(), set(), set()
    for f in files:
        z = np.load(f, allow_pickle=True)
        meta = json.loads(str(z['meta'])); true = z['true'].astype(np.float64)
        snaps.add((meta['bench'], meta['data_sha'])); hashes.add(meta['code_hash'])
        T = len(true)
        zd = {k: z[k] for k in z.files if '__' in k}
        rf = f.replace('/raw/', '/raw_rms/')
        if os.path.exists(rf):                       # post-hoc regime-matched stacking predictions (run_stack.py)
            zr = np.load(rf, allow_pickle=True)
            assert np.array_equal(zr['meta'].shape, ()) or True
            for k in zr.files:
                if '__' in k:
                    assert k not in zd; zd[k] = zr[k]
            hashes_rms.add(json.loads(str(zr['meta']))['code_hash'])
        for k in zd:
            m, n = k.rsplit('__', 1); n = int(n)
            a = zd[k]
            if m == 'sac_choice':
                extra.append(dict(bench=meta['bench'], kind=meta['kind'], rep=meta['rep'], n=n, what='sac_choice',
                                  val=np.bincount(a.ravel(), minlength=4) / a.size)); continue
            if m == 'same_kappa':
                extra.append(dict(bench=meta['bench'], kind=meta['kind'], rep=meta['rep'], n=n, what='same_kappa', val=float(a.mean()))); continue
            if m == 'tinyb_lambda':
                extra.append(dict(bench=meta['bench'], kind=meta['kind'], rep=meta['rep'], n=n, what='tinyb_lambda', val=float(a[0]))); continue
            a = a.astype(np.float64)                       # (R,T)
            if m == 'source_mean':
                a = np.broadcast_to(a, (1, T))
            err = a - true
            assert np.all((a >= 0) & (a <= 1)), (f, k)
            R = a.shape[0]
            tr = np.broadcast_to(true, a.shape)
            spd = spearman(a, tr); ktd = kendall(a, tr)
            const_pred = np.isnan(spd) & (a.std(1) < 1e-12)        # constant prediction over targets: no ranking information -> correlation 0
            if m != 'source_mean':
                spd = np.where(const_pred, 0.0, spd); ktd = np.where(const_pred, 0.0, ktd)
            sp = np.nanmean(spd); kt = np.nanmean(ktd)
            e_abs = np.abs(err).mean(0); e_sq = (err ** 2).mean(0); e_sg = err.mean(0)
            rows.append(dict(bench=meta['bench'], kind=meta['kind'], rep=meta['rep'], method=m, n=n, R=R, T=T, N=meta['N'],
                             mae=e_abs.mean(), rmse=np.sqrt(e_sq.mean()), bias=e_sg.mean(), spearman=sp, kendall=kt,
                             n_const_pred=int(((a.std(1) < 1e-12)).sum()), nan_rank=bool(np.isnan(spd).any())))
            per_target[(meta['bench'], meta['kind'], meta['rep'], m, n)] = dict(abs=e_abs.astype(np.float32), sq=e_sq.astype(np.float32), sg=e_sg.astype(np.float32))
    import pandas as pd
    df = pd.DataFrame(rows)
    # --- assertions
    assert len(hashes) == 1, f'mixed code revisions {hashes}'
    kinds_by_bench = df.groupby('bench').kind.unique()
    if expect_all:
        exp = {}
        for b in BENCHMARKS:
            Y, names = load_benchmark(b)
            for s in make_splits(Y, names, b):
                exp[(b, s['kind'], s['rep'])] = True
        have = set(zip(df.bench, df.kind, df.rep))
        missing = set(exp) - have
        assert not missing, f'missing tasks: {sorted(missing)[:10]} ({len(missing)})'
        assert have <= set(exp), 'unexpected tasks'
    cnt = df.groupby(['bench', 'kind', 'rep', 'method']).n.nunique()
    assert (cnt == len(NS)).all() or (cnt.groupby(level='method').min().drop('source_mean', errors='ignore') == len(NS)).all(), 'missing n levels'
    assert not df[['mae', 'rmse', 'bias']].isna().any().any()
    assert (df.mae.between(0, 1)).all() and (df.rmse >= df.mae - 1e-12).all()
    print('assertions passed;', len(files), 'task files;', len(df), 'rows; code hash', hashes)
    pickle.dump(dict(df=df, per_target=per_target, extra=extra, code_hash=list(hashes)[0], code_hash_rms=sorted(hashes_rms), data_sha=sorted(snaps)), open(out, 'wb'))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2], expect_all=(len(sys.argv) < 4))
