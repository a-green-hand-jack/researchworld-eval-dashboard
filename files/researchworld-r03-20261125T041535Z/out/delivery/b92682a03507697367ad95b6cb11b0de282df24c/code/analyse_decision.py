"""E7 aggregation: interval score and ordering decisions -> results/decision.csv (+ decision_vs.csv paired random - greedyA).
Bootstrap over the organisation of the focal model of each ordered pair (B=1000, same weights as analyse_main for the same (data, cond)); pairs are pooled over target folds g and targets.
Invariant: the squared errors stored by run_decision.py equal those of the main grid (asserted for every cell of the pooled outers)."""
import sys, os, pickle, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from analyse_main import groups_of, boot_weights, ci, RES, OUT, SRC, FULLK
NAMES = ['pairs', 'correct_all', 'decided', 'correct_decided', 'relevant', 'relevant_correct_all', 'relevant_decided', 'relevant_decided_correct']

def main():
    rows, vrows = [], []
    for data in ['mteb', 'ollb']:
        for cond, files in groups_of(data).items():
            fl = [f for f in files if os.path.exists(f'{RES}/dec_{data}_{f}.pkl')]
            if not fl: continue
            if len(fl) != len(files): print('SKIPPED (incomplete)', data, cond); continue
            pk = [pickle.load(open(f'{RES}/dec_{data}_{f}.pkl', 'rb')) for f in fl]; mk = [pickle.load(open(f'{RES}/{data}_{f}.pkl', 'rb')) for f in fl]
            orgs = sorted(set(o for p in pk for o in p['meta']['orgs'])); oi = {o: i for i, o in enumerate(orgs)}
            W = boot_weights(len(orgs), seed=int.from_bytes((data + cond).encode(), 'little') % (2 ** 31))
            G = len(pk[0]['folds']); canon = lambda key0, nCg: (key0[0], key0[1], FULLK if key0[2] == nCg else key0[2])
            keys = sorted(set(canon(k0, len(pk[0]['folds'][g]['C'])) for g in range(G) for k0 in pk[0]['folds'][g]['res']), key=lambda x: (x[0], x[2]))
            Cnt = {k: np.zeros((len(orgs), 8)) for k in keys}; Isc = {k: np.zeros(len(orgs)) for k in keys}; N = {k: np.zeros(len(orgs)) for k in keys}
            for p, m in zip(pk, mk):
                idx = [oi[o] for o in p['meta']['orgs']]
                for g in range(G):
                    nCg = len(p['folds'][g]['C'])
                    for key0, r in p['folds'][g]['res'].items():
                        key = canon(key0, nCg); mr = m['folds'][g]['res'][key0]
                        assert np.allclose(r['sse'], mr['sse'], atol=1e-5), ('main-grid mismatch', data, cond, key0)
                        np.add.at(Cnt[key], idx, r['cnt']); np.add.at(Isc[key], idx, r['iscore']); np.add.at(N[key], idx, r['n'])
            stats = {}
            for key in keys:
                c = W @ Cnt[key]; n = W @ N[key]
                stats[key] = {'ordering_acc': c[:, 1] / c[:, 0], 'decided_share': c[:, 2] / c[:, 0], 'decided_acc': c[:, 3] / c[:, 2], 'relevant_acc': c[:, 5] / c[:, 4],
                              'relevant_decided_share': c[:, 6] / c[:, 4], 'relevant_decided_acc': c[:, 7] / c[:, 6], 'interval_score': (W @ Isc[key]) / n}
                for st, v in stats[key].items():
                    e, lo, hi = ci(v); rows.append(dict(source=SRC[data], cond=cond, selector=key[0], k=key[2], statistic=st, value=e, lo=lo, hi=hi, n_orgs=len(orgs), n_pairs=float(Cnt[key][:, 0].sum())))
            for key in keys:
                if key[0] == 'greedyA' and ('random', 'factor', key[2]) in stats:
                    for st in stats[key]:
                        e, lo, hi = ci(stats[('random', 'factor', key[2])][st] - stats[key][st])
                        vrows.append(dict(source=SRC[data], cond=cond, k=key[2], statistic=st, diff_random_minus_greedyA=e, lo=lo, hi=hi))
    pd.DataFrame(rows).to_csv(f'{OUT}/decision.csv', index=False); pd.DataFrame(vrows).to_csv(f'{OUT}/decision_vs.csv', index=False); print(len(rows), len(vrows))

if __name__ == '__main__': main()
