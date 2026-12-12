"""Aggregate main-grid pickles -> CSV summaries with org-cluster bootstrap CIs.
usage: analyse_main.py [--quick]; reads /hutian/data/results/*.pkl, writes results/*.csv (versioned in git).
Source of randomness for every interval: resampling of test organisations (B=1000, weights shared by all configs so differences are paired)."""
import sys, os, glob, pickle, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from data import *
from exp import LEVELS, SELECTORS, PREDICTORS

SRC = {'mteb': 'mteb', 'ollb': 'ollb1'}
RES = '/hutian/data/results'; OUT = os.path.join(os.path.dirname(__file__), '..', 'results'); B = 1000; FULLK = 10 ** 6
QUICK = '--quick' in sys.argv
os.makedirs(OUT, exist_ok=True)

def groups_of(data):
    """condition label -> list of outer ids pooled together"""
    return {'lofo': [f'lofo_{i}' for i in range(5)], 'iid': [f'iid_{i}' for i in range(5)],
            'temporal_q0.4': ['temporal_0'], 'temporal_q0.6': ['temporal_1'], 'temporal_q0.8': ['temporal_2'], 'topq': ['topq_0']}

def load_cond(data, files):
    pk = [pickle.load(open(f'{RES}/{data}_{f}{"_quick" if QUICK else ""}.pkl', 'rb')) for f in files if os.path.exists(f'{RES}/{data}_{f}{"_quick" if QUICK else ""}.pkl')]
    return pk

def pooled(pk, G):
    """per target-fold g: dict config -> (orgs, SSE (n_org x |T|), N, cov) pooled over outers, merged by org name."""
    out = {}
    orgs = sorted(set(o for p in pk for o in p['meta']['orgs'])); oi = {o: i for i, o in enumerate(orgs)}
    for g in range(G):
        T = pk[0]['folds'][g]['T']; cfgs = {}
        nC = len(pk[0]['folds'][g]['C'])
        for key0 in pk[0]['folds'][g]['res']:
            key = (key0[0], key0[1], FULLK if key0[2] == nC else key0[2])      # |C| differs between target folds: canonical label for 'all of C'
            S = np.zeros((len(orgs), len(T))); N = np.zeros(len(orgs)); Cv = np.zeros((len(orgs), len(LEVELS) + 1)); dr = []
            for p in pk:
                r = p['folds'][g]['res'][key0]; idx = [oi[o] for o in p['meta']['orgs']]
                np.add.at(S, idx, r['sse']); np.add.at(N, idx, r['n'])
                if r['cov'] is not None: np.add.at(Cv, idx, r['cov'])
                dr.append(r['draw_rmse'])
            cfgs[key] = (S, N, Cv, np.concatenate(dr))
        out[g] = dict(T=T, cfg=cfgs)
    return orgs, out

def boot_weights(n_org, seed):
    rng = np.random.default_rng(seed)
    W = np.stack([np.bincount(rng.integers(0, n_org, n_org), minlength=n_org) for _ in range(B)]).astype(float)
    return np.vstack([np.ones(n_org), W])                     # row 0 = point estimate

def metric(P, W, key):
    """E: mean over g, t of RMSE_t -> vector over (point, boot)"""
    tot = 0
    for g, d in P.items():
        S, N, _, _ = d['cfg'][key]
        rm = np.sqrt((W @ S) / (W @ N)[:, None])
        tot = tot + rm.mean(1)
    return tot / len(P)

def coverage(P, W, key):
    tot = 0
    for g, d in P.items():
        S, N, Cv, _ = d['cfg'][key]; tot = tot + (W @ Cv) / (W @ N)[:, None]
    return tot / len(P)

def ci(v): return v[0], np.percentile(v[1:], 2.5), np.percentile(v[1:], 97.5)

def kstar(curve, ks, full, delta):
    """curve: dict k -> vector (point+boot); returns vector of k* (nan->|C| impossible since full satisfies)"""
    ok = np.stack([curve[k] <= (1 + delta) * full for k in ks])          # K x (B+1)
    first = np.array(ks, dtype=float)[ok.argmax(0)]; first[~ok.any(0)] = np.nan       # nan: no grid k reaches the reference (possible for the best-of-six reference); never 'k=1'
    return first

def main():
    rows, drows, covrows, krows, floorrows, refrows = [], [], [], [], [], []
    for data in ['mteb', 'ollb']:
        D = load_mteb() if data == 'mteb' else load_ollb()
        for cond, files in groups_of(data).items():
            pk = load_cond(data, files)
            if not pk: continue
            if len(pk) != len(files): print('WARNING incomplete', data, cond, len(pk), len(files))
            G = len(pk[0]['folds']); orgs, P = pooled(pk, G)
            W = boot_weights(len(orgs), seed=hash((data, cond)) % (2 ** 31) if False else int.from_bytes((data + cond).encode(), 'little') % (2 ** 31))
            keys = sorted(P[0]['cfg'].keys(), key=lambda x: (x[0], x[1], x[2]))
            ks = sorted(set(k[2] for k in keys)); fullk = ks[-1]; assert fullk == FULLK
            nCm = float(np.mean([len(pk[0]['folds'][g]['C']) for g in P]))
            Ev = {}
            for key in keys:
                v = metric(P, W, key); Ev[key] = v; e, lo, hi = ci(v)
                dsd = np.mean([P[g]['cfg'][key][3].std() for g in P])
                rows.append(dict(data=data, cond=cond, selector=key[0], predictor=key[1], k=(key[2] if key[2] != FULLK else int(round(nCm))), E=e, lo=lo, hi=hi, draw_sd=dsd, n_test=int(P[0]['cfg'][key][1].sum()), n_orgs=len(orgs), n_outer=len(pk), n_C=float(np.mean([len(pk[0]['folds'][g]['C']) for g in P])), n_T=float(np.mean([len(P[g]['T']) for g in P])), metric='std_rmse', source=SRC[data]))
                if key[1] == 'factor':
                    cv = coverage(P, W, key)
                    for a, lv in enumerate(LEVELS):
                        c, l, h = ci(cv[:, a]); covrows.append(dict(data=data, cond=cond, selector=key[0], k=key[2], level=lv, coverage=c, lo=l, hi=h))
                    c, l, h = ci(cv[:, -1]); covrows.append(dict(data=data, cond=cond, selector=key[0], k=key[2], level='mean_z2', coverage=c, lo=l, hi=h))
            # paired differences: both arms must exist on every (predictor, k) of the grid (matched cell keys)
            for ref in ['random', 'stratified', 'maxvar', 'qr', 'greedyMI', 'wrapper', 'greedyA']:
                assert all((ref, pr, k) in Ev for pr in PREDICTORS for k in ks[:-1]), ('unmatched cells', data, cond, ref)
            for pr in PREDICTORS:
                for k in ks[:-1]:
                    for ref in ['random', 'stratified', 'maxvar', 'qr', 'greedyMI', 'wrapper']:
                        if (ref, pr, k) in Ev and ('greedyA', pr, k) in Ev:
                            d = Ev[(ref, pr, k)] - Ev[('greedyA', pr, k)]; e, lo, hi = ci(d)
                            drows.append(dict(data=data, cond=cond, predictor=pr, k=k, contrast=f'{ref} - greedyA', diff=e, lo=lo, hi=hi, multiplicity='none: marginal 95% percentile CI (org bootstrap, shared weights)', adjusted=False))
            # reference: full-information error (all of C) per predictor, best-of-six (target-informed), measured sampling floor (OLLB)
            for pr in PREDICTORS:
                e, lo, hi = ci(Ev[('all', pr, fullk)])
                refrows.append(dict(source=SRC[data], cond=cond, reference=f'full-information, {pr}', value=e, lo=lo, hi=hi, optimistic_reference=False, n_test=int(P[0]['cfg'][('all', pr, fullk)][1].sum())))
            e, lo, hi = ci(np.min(np.stack([Ev[('all', q, fullk)] for q in PREDICTORS]), 0))
            refrows.append(dict(source=SRC[data], cond=cond, reference='full-information, best-of-six (min over predictors, target-informed)', value=e, lo=lo, hi=hi, optimistic_reference=True, n_test=int(P[0]['cfg'][('all', 'factor', fullk)][1].sum())))
            # k*
            for sel in ['greedyA', 'greedyMI', 'random', 'qr']:
                for pr in ['factor', 'ridge', 'knn', 'softimpute']:
                    if (sel, pr, ks[0]) not in Ev: continue
                    curve = {k: Ev[(sel, pr, k)] for k in ks[:-1]}; curve[fullk] = Ev[('all', pr, fullk)]
                    for refname, ref in [('same-predictor-full', Ev[('all', pr, fullk)]),
                                         ('best-of-six-full (target-informed)', np.min(np.stack([Ev[('all', q, fullk)] for q in PREDICTORS if ('all', q, fullk) in Ev]), 0))]:
                        for delta in (0.05, 0.1, 0.25):
                            kv = np.where(kstar(curve, ks, ref, delta) == FULLK, nCm, kstar(curve, ks, ref, delta))
                            nr = float(np.isnan(kv[1:]).mean()); ok_ = kv[1:][~np.isnan(kv[1:])]
                            krows.append(dict(data=data, cond=cond, selector=sel, predictor=pr, reference=refname, delta=delta, kstar=kv[0], lo=np.percentile(ok_, 2.5) if len(ok_) else np.nan, hi=np.percentile(ok_, 97.5) if len(ok_) else np.nan, absC=nCm,
                                              frac_of_C=kv[0] / nCm, optimistic_reference=refname.startswith('best-of-six'), source=SRC[data], not_reached_share=nr, reached_at_point=bool(~np.isnan(kv[0]))))
            # noise floor (OLLB only): measured sampling floor per target, standardised by that outer fold's training sd
            if data == 'ollb' and 'SE' in D:
                name_to_i = {n: i for i, n in enumerate(D['names'])}
                for g, d in P.items():
                    T = d['T']; Sfl = np.zeros((len(orgs), len(T))); oi = {o: i for i, o in enumerate(orgs)}
                    for p in pk:
                        sd = p['meta']['sd']
                        for n in p['meta']['test_names']:
                            i = name_to_i[n]; Sfl[oi[D['org'][i]]] += (D['SE'][i, T] / sd[T]) ** 2
                    d['floor_S'] = Sfl
                for key in [k for k in keys if k[0] in ('greedyA', 'all', 'random') and k[1] in ('factor', 'ridge')]:
                    num = 0; den = 0
                    for g, d in P.items():
                        S, N, _, _ = d['cfg'][key]; N_ = W @ N
                        num = num + ((W @ d['floor_S']) / N_[:, None]).mean(1); den = den + ((W @ S) / N_[:, None]).mean(1)
                    sh = num / den; e, lo, hi = ci(sh)
                    if key[:2] == ('all', 'factor'):
                        fl = 0
                        for g, d in P.items(): fl = fl + np.sqrt((W @ d['floor_S']) / (W @ d['cfg'][key][1])[:, None]).mean(1)
                        fe, fl_, fh = ci(fl / len(P))
                        refrows.append(dict(source='ollb1', cond=cond, reference='measured sampling floor (mean_t RMS of benchmark stderr / train sd)', value=fe, lo=fl_, hi=fh, optimistic_reference=False, n_test=int(P[0]['cfg'][key][1].sum())))
                    floorrows.append(dict(cond=cond, selector=key[0], predictor=key[1], k=key[2], floor_msq=ci(num / len(P))[0], err_msq=ci(den / len(P))[0], share=e, lo=lo, hi=hi))
    sfx = sfx_ = '_quick' if QUICK else ''
    # structure (C1) and fitted unique-variance floor, from fa_floor.py outputs
    srows = []
    for f in sorted(glob.glob(f'{RES}/fa_*.json')):
        j = json.load(open(f)); j['source'] = SRC[j['data']]; j['by_cat'] = json.dumps(j.pop('shared_share_by_cat')); j['ll_by_rank'] = json.dumps(j.pop('heldout_ll_by_rank')); j.pop('unique_floor_by_tfold'); srows.append(j)
    if srows:
        S_ = pd.DataFrame(srows); S_.to_csv(f'{OUT}/structure{sfx_}.csv', index=False)
        for (src, sc), g in S_.groupby(['source', 'scheme']):
            refrows.append(dict(source=src, cond=sc, reference='fitted unique-variance floor (mean_t sqrt(D_t), in-sample FA at selected rank; optimistic)', value=g.unique_floor_rmse.mean(), lo=g.unique_floor_rmse.min(), hi=g.unique_floor_rmse.max(), optimistic_reference=True, n_test=np.nan))
    # T1 conditions table: one row per (source, cond): E at k=4,8,16 for greedyA+factor and random+factor, k*(0.1)
    cd = pd.DataFrame(rows); kd = pd.DataFrame(krows); trows = []
    for (src, cond), g in cd.groupby(['source', 'cond']):
        for refname in ['same-predictor-full', 'best-of-six-full (target-informed)']:
            kk = kd[(kd.source == src) & (kd.cond == cond) & (kd.selector == 'greedyA') & (kd.predictor == 'factor') & (kd.delta == 0.1) & (kd.reference == refname)]
            row = dict(source=src, cond=cond, optimistic_reference=refname.startswith('best-of-six'), kstar_ref=refname)
            if len(kk): row.update(kstar_0_1=kk.kstar.iloc[0], kstar_lo=kk.lo.iloc[0], kstar_hi=kk.hi.iloc[0], absC=kk.absC.iloc[0])
            for sel in ['greedyA', 'random']:
                for k in (4, 8, 16):
                    h = g[(g.selector == sel) & (g.predictor == 'factor') & (g.k == k)]
                    if len(h): row.update({f'{sel}_k{k}_E': h.E.iloc[0], f'{sel}_k{k}_lo': h.lo.iloc[0], f'{sel}_k{k}_hi': h.hi.iloc[0]})
            h = g[(g.selector == 'all') & (g.predictor == 'factor')]
            if len(h): row.update(full_E=h.E.iloc[0], full_lo=h.lo.iloc[0], full_hi=h.hi.iloc[0], n_test=h.n_test.iloc[0], n_orgs=h.n_orgs.iloc[0])
            trows.append(row)
    fb = None
    if os.path.exists(f'{OUT}/ridge_fallback.csv') and not QUICK: fb = pd.read_csv(f'{OUT}/ridge_fallback.csv')     # code/ridge_fallback.py: share of ridge predictions that hit the zero fallback
    def add_fb(df, kind):
        if fb is None: return df
        df = df.copy(); df['ridge_fallback_share'] = np.nan
        for i, r_ in df.iterrows():
            if kind == 'curves' and r_.predictor != 'ridge': continue
            if kind == 'reference' and r_.reference != 'full-information, ridge': continue
            sel = 'all' if kind == 'reference' else r_.selector; k_ = FULLK if sel == 'all' else r_.k
            h = fb[(fb.source == r_.source) & (fb.cond == r_.cond) & (fb.selector == sel) & (fb.k == k_)]
            if len(h): df.loc[i, 'ridge_fallback_share'] = h.fallback_share.iloc[0]
        return df
    for name, r in [('conditions', trows), ('reference', refrows), ('curves', rows), ('selector_diffs', drows), ('calibration', covrows), ('kstar', krows), ('noise_floor', floorrows)]:
        df = pd.DataFrame(r)
        if name in ('curves', 'reference'): df = add_fb(df, name)
        df.to_csv(f'{OUT}/{name}{sfx}.csv', index=False); print(name, df.shape)
    # invariants
    c = pd.DataFrame(rows); assert not c.duplicated(['data', 'cond', 'selector', 'predictor', 'k']).any()
    bad = c[~((c.lo <= c.E + 1e-9) & (c.E <= c.hi + 1e-9))]; print('E outside its percentile CI (bootstrap bias) rows:', len(bad), 'of', len(c))

if __name__ == '__main__': main()
