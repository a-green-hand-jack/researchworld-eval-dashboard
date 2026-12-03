"""usage: run_main.py DATA SCHEME OUTER_ID [--quick]
DATA in {mteb, ollb}; SCHEME in {lofo, iid, temporal, topq}. One job = one outer fold, all 5 target folds. Output: /hutian/data/results/<data>_<scheme>_<outer>.pkl"""
import sys, os, pickle, time, json
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from exp import *
from data import *

KS = {'mteb': [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 24, 32, 48, 64, 100], 'ollb': [1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 30, 40]}
OUTDIR = '/hutian/data/results'

def split(D, scheme, outer, seed=7):
    X = D['X']; comp = ~np.isnan(X).any(1); org = D['org']; n = len(X)
    pool = np.where(comp)[0]
    if scheme == 'lofo':
        uo = np.array(sorted(set(org[pool]))); fo = group_folds(uo, 5, seed)[outer]
        test = pool[np.isin(org[pool], fo)]; train = np.where(~np.isin(org, fo))[0]
    elif scheme == 'iid':
        rng = np.random.default_rng(seed); perm = rng.permutation(len(pool)); test = np.sort(pool[perm[outer::5]])
        train = np.setdiff1d(np.arange(n), test)
    elif scheme == 'temporal':
        q = [0.4, 0.6, 0.8][outer]; dts = D['date']; ok = ~np.isnat(dts)
        cut = np.quantile(dts[pool][ok[pool]].astype('datetime64[s]').astype(np.int64), q).astype('datetime64[s]')
        test = pool[ok[pool] & (dts[pool] >= cut)]; train = np.where(ok & (dts < cut))[0]
    elif scheme == 'topq':
        m = np.nanmean(X, 1); thr = np.quantile(m[pool], 0.8)
        test = pool[m[pool] >= thr]; train = np.where(~(np.isin(np.arange(n), test) | (np.nan_to_num(m, nan=-9) >= thr)))[0]
    return train, test

def main():
    data, scheme, outer = sys.argv[1], sys.argv[2], int(sys.argv[3]); quick = '--quick' in sys.argv
    D = load_mteb() if data == 'mteb' else load_ollb()
    train, test = split(D, scheme, outer)
    X = D['X']; Xtr = X[train]; mu, sd = col_stats(Xtr)
    Ztr = (Xtr - mu) / sd; Zte = (X[test] - mu) / sd
    org_t = D['org'][test]; uo, org_idx = np.unique(org_t, return_inverse=True)
    tf = target_folds(D['cat']); P = list(range(X.shape[1]))
    t0 = time.time(); out = dict(meta=dict(data=data, scheme=scheme, outer=outer, n_train=len(train), n_test=len(test), orgs=list(uo), test_names=[D['names'][i] for i in test],
                                           train_names=[D['names'][i] for i in train], tfolds=tf, sd=sd, mu=mu, ks=KS[data], n_obs_density=float(np.mean(~np.isnan(Xtr)))), folds={})
    outer_o = Outer(Ztr, (data, scheme, outer)); out['meta'].update(r_ll=outer_o.r_ll, ll=outer_o.ll, outer_fit_time=outer_o.fit_time)
    print('outer fitted', outer_o.fit_time, 'r_ll', outer_o.r_ll, 'train', len(train), 'test', len(test), flush=True)
    for g in range(TFOLDS if not quick else 1):
        T = tf[g]; C = [j for j in P if j not in T]
        f = Fold(outer_o, Zte, C, T, D['cat'], sd)
        res, sets = run_fold(f, KS[data] if not quick else [1, 4, 16], org_idx, len(uo), n_draws=6 if not quick else 2)
        out['folds'][g] = dict(res=res, sets=sets, T=T, C=C); print('tfold', g, 'done', time.time() - t0, flush=True)
    out['meta']['runtime'] = time.time() - t0
    os.makedirs(OUTDIR, exist_ok=True)
    fn = f'{OUTDIR}/{data}_{scheme}_{outer}{"_quick" if quick else ""}.pkl'
    pickle.dump(out, open(fn, 'wb')); print('saved', fn, out['meta']['runtime'], flush=True)

if __name__ == '__main__': main()
