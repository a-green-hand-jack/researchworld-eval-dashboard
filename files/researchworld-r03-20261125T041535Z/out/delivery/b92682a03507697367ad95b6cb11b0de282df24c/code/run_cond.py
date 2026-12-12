"""Second grid (conditions): lofo with a perturbed training history, or another organisation partition / scoring rule / pool; reduced selector, predictor and k sets.
usage: run_cond.py DATA COND OUTER [--quick]
DATA in {mteb, ollb}; OUTER in 0..4 (organisation fold of the partition used by COND).
COND (all perturb the HISTORY only; test models, target folds and everything evaluated stay those of the main lofo grid unless stated):
  size50, size25   random 50 % / 25 % of the history rows (seeded from the key)
  dens50, dens25   each observed history entry kept independently with prob .5 / .25 (rows left with < ceil(.1 p) observations dropped)
  mnar             each observed history entry removed with prob .5*Phi(-z), z = entry standardised on the full history (low scores more often missing; mean removal ~ 25 %);
                   mu, sd are then re-estimated on the thinned history (what an analyst would do)
  part11, part13   lofo with organisation partition seeds 11 / 13 (main grid: 7): test sets differ from the main grid
  ruleB            (mteb) test-split-only scores, same pool and rows
  blk120, blk150   (mteb) smaller pools of better-covered tasks: mmin=120 (150 tasks) / 150 (78 tasks); different test/target sets
Output /hutian/data/results/c_<data>_<cond>_<outer>.pkl, same layout as the main pickles (read by analyse_cond.py)."""
import sys, os, pickle, time
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np
from scipy.stats import norm
from exp import *
from lib import FALLBACKS
from data import *
from run_main import split, OUTDIR

SEL = ['random', 'greedyA', 'qr']; PRED = ['meanshift', 'knn', 'softimpute', 'factor']
KS = {'mteb': [2, 4, 8, 16, 32, 64], 'ollb': [2, 4, 8, 16, 30]}

def perturb(Xtr, cond, key):
    rng = np.random.default_rng(seed_of(*key, 'perturb')); X = Xtr.copy(); p = X.shape[1]
    if cond.startswith('size'):
        f = int(cond[4:]) / 100; keep = np.sort(rng.choice(len(X), int(round(f * len(X))), replace=False)); return X[keep], keep
    if cond.startswith('dens'):
        d = int(cond[4:]) / 100; X[rng.random(X.shape) > d] = np.nan
    if cond == 'mnar':
        mu, sd = col_stats(X); z = (X - mu) / sd; pm = 0.5 * norm.cdf(-z); X[(rng.random(X.shape) < pm) & ~np.isnan(X)] = np.nan
    keep = np.where((~np.isnan(X)).sum(1) >= int(np.ceil(0.1 * p)))[0]
    return X[keep], keep

def main():
    data, cond, outer = sys.argv[1], sys.argv[2], int(sys.argv[3]); quick = '--quick' in sys.argv
    kw = {}
    if cond == 'ruleB': kw['rule'] = 'B'
    if cond == 'blk120': kw['mmin'] = 120
    if cond == 'blk150': kw['mmin'] = 150
    D = load_mteb(**kw) if data == 'mteb' else load_ollb()
    seed = {'part11': 11, 'part13': 13}.get(cond, 7)
    train, test = split(D, 'lofo', outer, seed=seed)
    X = D['X']; key = (data, cond, outer)
    pert = cond in ('size50', 'size25', 'dens50', 'dens25', 'mnar')
    Xtr, keep = perturb(X[train], cond, key) if pert else (X[train], np.arange(len(train)))
    mu, sd = col_stats(Xtr); Ztr = (Xtr - mu) / sd; Zte = (X[test] - mu) / sd
    Zclean = ((X[train][keep] - mu) / sd) if pert else None      # clean calibration rows for tuning (see exp.Outer)
    org_t = D['org'][test]; uo, org_idx = np.unique(org_t, return_inverse=True)
    tf = target_folds(D['cat']); P = list(range(X.shape[1])); ks = KS[data]
    t0 = time.time(); out = dict(meta=dict(data=data, scheme='lofo', cond=cond, outer=outer, n_train=len(Xtr), n_train_before=len(train), n_test=len(test), orgs=list(uo), test_names=[D['names'][i] for i in test],
                                           tfolds=tf, sd=sd, mu=mu, ks=ks, n_obs_density=float(np.mean(~np.isnan(Xtr))), p=X.shape[1], partition_seed=seed), folds={})
    o = Outer(Ztr, key, Zclean=Zclean, cap_rank_by_n=True); out['meta'].update(r_ll=o.r_ll, ll=o.ll, outer_fit_time=o.fit_time)
    print('outer fitted', o.fit_time, 'r_ll', o.r_ll, 'train', len(Xtr), 'of', len(train), 'test', len(test), 'density', out['meta']['n_obs_density'], flush=True)
    for g in range(5 if not quick else 1):
        T = tf[g]; C = [j for j in P if j not in T]
        f = Fold(o, Zte, C, T, D['cat'], sd)
        res, sets = run_fold(f, ks if not quick else [4, 16], org_idx, len(uo), selectors=SEL, predictors=PRED, n_draws=4 if not quick else 2)
        out['folds'][g] = dict(res=res, sets=sets, T=T, C=C); print('tfold', g, 'done', time.time() - t0, flush=True)
    out['meta']['runtime'] = time.time() - t0; out['meta']['fallbacks'] = dict(FALLBACKS)
    fn = f'{OUTDIR}/c_{data}_{cond}_{outer}{"_quick" if quick else ""}.pkl'; pickle.dump(out, open(fn, 'wb')); print('saved', fn, out['meta']['runtime'], flush=True)

if __name__ == '__main__': main()
