"""H3 (DESIGN §6): adaptive vs static greedy A. Delta_ad(k) = E(static greedyA) - E(adaptive), factor predictor, lofo, paired CI over test organisations (1,000 resamples; training history fixed).
Verdict rule fixed in DESIGN §6: equivalence margin +-0.01 std-RMSE; '≈' iff CI inside (-0.01, 0.01); 'adaptive helps' iff lower CI > 0.01; 'adaptive hurts' iff upper CI < -0.01; otherwise inconclusive.
Check: the static arm must equal the main-grid greedyA+factor value (same Outer key). Output results/adaptive.csv."""
import os, sys, pickle
sys.path.insert(0, os.path.dirname(__file__))
from analyse_main import *
OUT = os.path.join(os.path.dirname(__file__), '..', 'results'); MARGIN = 0.01

def main():
    rows = []
    for data in ['mteb', 'ollb']:
        fs = [f'{RES}/ad_{data}_lofo_{i}.pkl' for i in range(5)]
        if not all(os.path.exists(f) for f in fs): print('SKIPPED (incomplete)', data); continue
        ad = [pickle.load(open(f, 'rb')) for f in fs]; mk = load_cond(data, groups_of(data)['lofo'])
        G = len(ad[0]['folds']); orgs, Pa = pooled(ad, G); orgs_m, Pm = pooled(mk, G); assert orgs == orgs_m
        assert all(a['meta']['test_names'] == b['meta']['test_names'] for a, b in zip(sorted(ad, key=lambda x: x['meta']['outer']), sorted(mk, key=lambda x: x['meta']['outer'])))
        W = boot_weights(len(orgs), seed=int.from_bytes((data + 'lofo').encode(), 'little') % (2 ** 31))
        for k in sorted(set(x[2] for x in Pa[0]['cfg'] if x[0] == 'adaptive')):
            st, ac, mn = metric(Pa, W, ('greedyA', 'factor', k)), metric(Pa, W, ('adaptive', 'factor', k)), metric(Pm, W, ('greedyA', 'factor', k))
            assert abs(st[0] - mn[0]) < 1e-9, ('static arm differs from main grid', data, k, st[0], mn[0])
            d = st - ac; e, lo, hi = ci(d)
            verdict = 'adaptive helps' if lo > MARGIN else 'adaptive hurts' if hi < -MARGIN else 'approximately equal (within ±0.01)' if (lo > -MARGIN and hi < MARGIN) else 'inconclusive'
            rows.append(dict(source=SRC[data], k=k, E_static=st[0], E_adaptive=ac[0], delta_ad=e, lo=lo, hi=hi, margin=MARGIN, verdict=verdict, n_test=int(sum(len(a['meta']['test_names']) for a in ad))))
    d = pd.DataFrame(rows); d.to_csv(f'{OUT}/adaptive.csv', index=False); print(d.round(4).to_string())

if __name__ == '__main__': main()
