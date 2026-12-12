"""Aggregate the second grid (run_cond.py pickles) -> results/cond_*.csv. Same estimator and source of randomness as analyse_main.py (bootstrap of test organisations, B=1000,
weights shared by every configuration of a (data, cond) group; conditions with the SAME test models as main lofo (size*, dens*, mnar) use the main-lofo weights, so differences are paired).
usage: analyse_cond.py [--quick]"""
import sys, os, glob, pickle, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import analyse_main as A
from analyse_main import pooled, boot_weights, metric, ci, kstar, FULLK, SRC, RES, OUT
from run_cond import SEL, PRED

PAIRED = ['size50', 'size25', 'dens50', 'dens25', 'mnar']; OTHER = ['part11', 'part13', 'ruleB', 'blk120', 'blk150']
def load(data, cond, n=5):
    suffix = '_quick' if A.QUICK else ''
    return [pickle.load(open(f'{RES}/c_{data}_{cond}_{i}{suffix}.pkl', 'rb')) for i in range(n) if os.path.exists(f'{RES}/c_{data}_{cond}_{i}{suffix}.pkl')]
def load_main(data): return [pickle.load(open(f'{RES}/{data}_lofo_{i}.pkl', 'rb')) for i in range(5)]

def curves(data, cond, pk, W, orgs, P):
    Ev = {}
    for key in sorted(P[0]['cfg']): Ev[key] = metric(P, W, key)
    return Ev

def main():
    rows, drows, krows, hrows = [], [], [], []
    for data in ['mteb', 'ollb']:
        mk = load_main(data) if os.path.exists(f'{RES}/{data}_lofo_4.pkl') else None
        if mk is not None:
            G = len(mk[0]['folds']); orgs_m, Pm = pooled(mk, G)
            Wm = boot_weights(len(orgs_m), seed=int.from_bytes((data + 'lofo').encode(), 'little') % (2 ** 31))
            Evm = {k: metric(Pm, Wm, k) for k in Pm[0]['cfg'] if k[0] in SEL + ['all'] and k[1] in PRED}
        for cond in PAIRED + OTHER:
            pk = load(data, cond)
            if not pk: continue
            if len(pk) != 5: print('SKIPPED (incomplete)', data, cond, len(pk)); continue
            G = len(pk[0]['folds']); orgs, P = pooled(pk, G)
            paired = cond in PAIRED
            if paired:
                assert mk is not None and orgs == orgs_m and all(a['meta']['test_names'] == b['meta']['test_names'] for a, b in zip(sorted(pk, key=lambda x: x['meta']['outer']), sorted(mk, key=lambda x: x['meta']['outer']))), 'test sets differ from main lofo'
                W = Wm
            else: W = boot_weights(len(orgs), seed=int.from_bytes((data + cond).encode(), 'little') % (2 ** 31))
            Ev = {k: metric(P, W, k) for k in P[0]['cfg']}
            ks = sorted(set(k[2] for k in Ev)); nCm = float(np.mean([len(pk[0]['folds'][g]['C']) for g in P]))
            meta = dict(n_train=np.mean([p['meta']['n_train'] for p in pk]), n_train_before=np.mean([p['meta']['n_train_before'] for p in pk]), density=np.mean([p['meta']['n_obs_density'] for p in pk]),
                        r_ll=json.dumps([p['meta']['r_ll'] for p in sorted(pk, key=lambda x: x['meta']['outer'])]))
            for key, v in Ev.items():
                e, lo, hi = ci(v)
                rows.append(dict(source=SRC[data], cond=cond, selector=key[0], predictor=key[1], k=(key[2] if key[2] != FULLK else int(round(nCm))), E=e, lo=lo, hi=hi, n_test=int(P[0]['cfg'][key][1].sum()),
                                 n_orgs=len(orgs), n_C=nCm, paired_with_main_lofo=paired, **meta))
                if paired and key in Evm:
                    d = v - Evm[key]; e, lo, hi = ci(d)
                    drows.append(dict(source=SRC[data], cond=cond, selector=key[0], predictor=key[1], k=(key[2] if key[2] != FULLK else int(round(nCm))), D_cond=e, lo=lo, hi=hi))
            # k* (same-predictor full reference of the same condition)
            for sel in ['greedyA', 'random', 'qr']:
                for pr in PRED:
                    curve = {k: Ev[(sel, pr, k)] for k in ks if k != FULLK}; curve[FULLK] = Ev[('all', pr, FULLK)]
                    for delta in (0.05, 0.1, 0.25):
                        kv = kstar(curve, ks, Ev[('all', pr, FULLK)], delta); kv = np.where(kv == FULLK, nCm, kv)
                        krows.append(dict(source=SRC[data], cond=cond, selector=sel, predictor=pr, delta=delta, kstar=kv[0], lo=np.percentile(kv[1:], 2.5), hi=np.percentile(kv[1:], 97.5), absC=nCm))   # same-predictor reference: always reached at |C|
            # H4 decision rule (greedyA + factor): D_cond(k) vs the selection gain under main lofo, paired
            if paired:
                for k in [k for k in ks if k != FULLK]:
                    D = Ev[('greedyA', 'factor', k)] - Evm[('greedyA', 'factor', k)]; Dsel = Evm[('random', 'factor', k)] - Evm[('greedyA', 'factor', k)]
                    for nm, v in [('D_cond', D), ('Delta_sel_main', Dsel), ('D_cond - Delta_sel_main', D - Dsel)]:
                        e, lo, hi = ci(v); hrows.append(dict(source=SRC[data], cond=cond, k=k, quantity=nm, value=e, lo=lo, hi=hi))
    sfx = '_quick' if A.QUICK else ''
    for name, r in [('cond_curves', rows), ('cond_vs_main', drows), ('cond_kstar', krows), ('cond_h4', hrows)]:
        pd.DataFrame(r).to_csv(f'{OUT}/{name}{sfx}.csv', index=False); print(name, len(r))
    c = pd.DataFrame(rows); assert not c.duplicated(['source', 'cond', 'selector', 'predictor', 'k']).any()

if __name__ == '__main__': main()
