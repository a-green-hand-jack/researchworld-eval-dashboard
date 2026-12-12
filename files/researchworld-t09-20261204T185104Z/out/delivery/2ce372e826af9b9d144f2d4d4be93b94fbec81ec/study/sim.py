"""Paired experiment simulator; one record per graph/design/draw/mechanism/estimator."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
import itertools
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
from scipy.special import logsumexp
from scipy.stats import t
from sklearn.ensemble import HistGradientBoostingRegressor

from study.graphs import graph, partition, support

BASE_SEED = 593162
N_MAIN = 200
N_FLEX = 100
SIGMA = .5
BETA = .2
BASE = ('null', 'linear', 'cubic', 'tail', 'degree', 'twohop', 'mixed')


def rng(*seeds):
    return np.random.default_rng(np.random.SeedSequence([BASE_SEED, *seeds]))


def cases(suite):
    if suite == 'main':
        yield from itertools.product(('regular',), (768, 3072, 12288), (8,32,96), range(4))
        yield from itertools.product(('ba','ws','sbm','diffuse'), (3072,), (32,), range(4))
        yield from [('snap',0,0,0), ('stanford',0,0,0)]
    elif suite == 'flex':
        yield from [('regular',3072,d,0) for d in (8,32,96)]
        yield from [('sbm',3072,32,0), ('snap',0,0,0), ('stanford',0,0,0)]
    elif suite == 'stress':
        yield from [('regular',3072,d,i) for i in range(4) for d in (8,96)]
        yield from [('sbm',3072,32,i) for i in range(4)]
        yield from [('snap',0,0,0), ('stanford',0,0,0)]


def signal(z, s, r, v):
    u = 2*s-1
    return {
        'null': np.zeros_like(s),
        'linear': s,
        'cubic': .5*(1+u**3),
        'tail': 5*np.maximum(s-.8,0),
        'degree': (1+.8*v)*s,
        'twohop': r,
        'mixed': (.5+.8*v)*s + .8*z*s + .6*r,
    }


def features(z, s, r, x, wx, v):
    return np.column_stack((np.ones_like(z), x, wx, v, z, s, s*s, (2*s-1)**3,
                            z*s, z*s*s, z*(2*s-1)**3, v*z, v*s, r, np.maximum(s-.8,0)))


def bases(v, flexible):
    base = [0,1,2] + ([] if np.std(v) < 1e-10 else [3])
    lin = base + [4,5]
    cub = lin + [6,7]
    rich = cub + [8,9,10] + ([] if 3 not in base else [11,12])
    return {'linear': lin, 'quadratic': lin+[6], 'cubic': cub, 'rich1': rich,
            'rich2': rich+[13], 'tail_oracle': lin+[14],
            **({'direct_only': base+[4]} if flexible else {})}


def snipe(k, a):
    """Endpoint contrasts of degree <=1 and <=3 in independent fair bits."""
    v = 2*a-k
    return 2*v, 2*(v+(v**3-(3*k-2)*v)/6)


def exposure_weights(p, treated, control):
    """No numerical 0/0 for unobserved events; undefined Hájek has no fallback."""
    wp, wm = np.zeros((2,len(p)))
    wp[treated] = 1/p[treated]
    wm[control] = 1/p[control]
    if not (np.isfinite(wp).all() and np.isfinite(wm).all()):
        raise FloatingPointError('Realized event has nonrepresentable inverse probability')
    ht = (wp-wm)/len(p)
    hajek = (wp/wp.sum()-wm/wm.sum()) if treated.any() and control.any() else None
    return ht, hajek


def svd_fit(X, c):
    """OLS with an estimability check on the contrast, not an arbitrary rank fallback."""
    U, s, Vh = np.linalg.svd(X, full_matrices=False)
    keep = s > s[0]*1e-10
    u, v = U[:,keep], Vh[keep,:]
    if np.linalg.norm(v.T@(v@c)-c) > 1e-8*max(1.,np.linalg.norm(c)):
        return None
    L = v.T/s[keep]
    return u, L, u@(c@L)


def conditional(w, mean, tau, physical, rho, sigma=SIGMA):
    """Oracle signed conditional bias and variance, for linear-in-Y estimates."""
    noise = sigma**2 * ((1-rho)*(w@w) + rho*np.sum(np.bincount(physical, weights=w)**2))
    return w@mean-tau, noise


@lru_cache(maxsize=128)
def critical(df):
    return t.ppf(.975, df)


def run_case(args):
    spec, suite, data, output, reps = args
    start = time.perf_counter()
    kind, nn, dd, gi = spec
    gid = ['regular','ba','ws','sbm','diffuse','snap','stanford'].index(kind)
    gseed = int(rng(0,gid,nn,dd,gi).integers(2**30))
    g, a = graph(kind, nn, dd, gseed, data)
    d = np.asarray(a.sum(axis=1)).astype(int)
    n = len(d)
    degree_scale = np.tanh(np.log(d/d.mean()))
    v = degree_scale-degree_scale.mean()
    phys = partition(g, gseed)
    designs = {'individual': np.arange(n), 'aligned': phys,
               'shuffled': rng(1,gseed).permutation(phys)}
    if suite == 'stress':
        designs = {'individual': np.arange(n), 'aligned': phys,
                   'aligned_coarse': partition(g,gseed,.75), 'aligned_fine': partition(g,gseed,6.)}
    x = rng(2,gseed).standard_normal(n)
    wx = (a@x)/d
    baseline = .4*x+.3*wx
    ones, zeros = np.ones(n), np.zeros(n)
    end0, end1 = (features(z,z,z,x,wx,v) for z in (zeros,ones))
    contrast = np.mean(end1-end0, axis=0)
    zrow = {'kind':kind, 'n_target':nn, 'd_target':dd, 'graph_index':gi, 'graph_seed':gseed, 'n':n}
    fit_cols = bases(v, suite == 'flex')
    if suite == 'flex':
        combinations = [(m,.8,0.) for m in ('linear','cubic','tail')]
    elif suite == 'main':
        combinations = [(m,.8,0.) for m in BASE]
    else:
        combinations = [(m,gam,rho) for m in ('linear','cubic','tail')
                        for gam,rho in ((.2,0.),(.8,0.),(1.6,0.),(.8,.5))]
    rows, support_rows, graph_rows = [], [], []
    for design, assignment_groups in designs.items():
        k_tot = assignment_groups.max()+1
        closed, k, pi, pi_rel, pi_tail = support(a, assignment_groups)
        p_sum = float(pi_tail.sum())
        sizes = np.bincount(assignment_groups)
        graph_rows.append(dict(zrow, design=design, edge_count=int(a.nnz//2), d_mean=d.mean(),
                               d_min=int(d.min()), d_max=int(d.max()), d_q90=np.quantile(d,.9),
                               clusters=int(k_tot), effective_clusters=n**2/(sizes@sizes),
                               cut_share=np.mean(assignment_groups[a.nonzero()[0]]!=assignment_groups[a.indices]),
                               e_full=2*pi.sum(), e_relaxed=2*pi_rel.sum(), e_tail=p_sum,
                               rmse_min_bound=.4*np.sqrt(max(0.,1-p_sum)),
                               log10_ht_noise_floor=(np.log(2*SIGMA**2)-2*np.log(n)+logsumexp(k*np.log(2)))/np.log(10)))
        for rep in range(reps):
            assignment_id = ('individual','aligned','shuffled','aligned_coarse','aligned_fine').index(design)
            ar = rng(3,gseed,rep,assignment_id)
            bits, bits_test = ar.integers(0,2,(2,k_tot)).astype(float)
            z, ztest = bits[assignment_groups], bits_test[assignment_groups]
            s, stest = (a@z)/d, (a@ztest)/d
            r, rtest = (a@s)/d, (a@stest)/d
            X, Xtest = (features(zz, ss, rr, x, wx, v) for zz, ss, rr in ((z,s,r),(ztest,stest,rtest)))
            full_plus, full_minus = (z==1)&(s==1), (z==0)&(s==0)
            rel_plus, rel_minus = (z==1)&(s>=.75), (z==0)&(s<=.25)
            support_rows.append(dict(zrow, design=design, rep=rep, z_mean=z.mean(), s_sd=s.std(),
                                     full_plus=full_plus.sum(), full_minus=full_minus.sum(),
                                     relaxed_plus=rel_plus.sum(), relaxed_minus=rel_minus.sum(),
                                     tail_count=np.count_nonzero(s>.8)))
            fixed = {}
            dp, dm = z==1, z==0
            fixed['dim'] = dp/dp.sum()-dm/dm.sum() if dp.any() and dm.any() else None
            fixed['ht'], fixed['hajek'] = exposure_weights(pi, full_plus, full_minus)
            fixed['ht75'], fixed['hajek75'] = exposure_weights(pi_rel, rel_plus, rel_minus)
            fixed['snipe1'], fixed['snipe3'] = (w/n for w in snipe(k, closed@bits))
            ols = {key: svd_fit(X[:,cols],contrast[cols]) for key,cols in fit_cols.items()}
            cols_flex = [1,2,3,4,5]
            common = rng(4,gseed,rep)
            eps, eta = common.standard_normal(n), common.standard_normal(phys.max()+1)[phys]
            f, ft = signal(z,s,r,v), signal(ztest,stest,rtest,v)
            f0, f1 = signal(zeros,zeros,zeros,v), signal(ones,ones,ones,v)
            for mech, gam, rho in combinations:
                mu = baseline + BETA*z + gam*f[mech]
                mutest = baseline + BETA*ztest + gam*ft[mech]
                tau = BETA + gam*np.mean(f1[mech]-f0[mech])
                y = mu + SIGMA*(np.sqrt(1-rho)*eps+np.sqrt(rho)*eta)
                key = dict(zrow, design=design, rep=rep, mech=mech, gamma=gam, rho=rho, tau=tau)
                for method, w in fixed.items():
                    row = dict(key, method=method, estimate=np.nan, cbias=np.nan, cvar=np.nan)
                    if w is not None:
                        bias, var = conditional(w,mu,tau,phys,rho)
                        row.update(estimate=w@y, cbias=bias, cvar=var)
                    rows.append(row)
                for method, fit in ols.items():
                    row = dict(key, method=method, estimate=np.nan, cbias=np.nan, cvar=np.nan)
                    if fit is not None:
                        U, L, w = fit
                        proj = U.T@y
                        coef = L@proj
                        bias, var = conditional(w,mu,tau,phys,rho)
                        df = n-U.shape[1]
                        sd = np.sqrt((w@w)*np.sum((y-U@proj)**2)/df)
                        half = critical(df)*sd
                        row.update(estimate=w@y, cbias=bias, cvar=var,
                                   pred_mse=np.mean((Xtest[:,fit_cols[method]]@coef-mutest)**2),
                                   amp=n*(w@w), half=half, covered=np.abs(w@y-tau)<=half)
                    rows.append(row)
                if suite == 'flex':
                    learner = HistGradientBoostingRegressor(max_iter=100, learning_rate=.08,
                              max_leaf_nodes=15,min_samples_leaf=20,l2_regularization=1.,
                              early_stopping=False,random_state=gseed)
                    learner.fit(X[:,cols_flex], y)
                    endval = learner.predict(np.vstack((end1[:,cols_flex],end0[:,cols_flex])))
                    testval = learner.predict(Xtest[:,cols_flex])
                    rows.append(dict(key, method='boost', estimate=np.mean(endval[:n]-endval[n:]),
                                     pred_mse=np.mean((testval-mutest)**2)))
    stem = f'{kind}_{nn}_{dd}_{gi}'
    for key, records in [('cases',rows),('support',support_rows),('graphs',graph_rows)]:
        pd.DataFrame(records).to_csv(Path(output)/f'{stem}.{key}.csv.gz',index=False,
                                      compression={'method':'gzip','mtime':0})
    print(f'{suite}/{stem}: {len(rows):,} case rows, {time.perf_counter()-start:.1f} seconds',flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('suite', choices=('main','flex','stress'))
    p.add_argument('--data', default='data')
    p.add_argument('--output', required=True)
    p.add_argument('--workers', type=int, default=1)
    p.add_argument('--reps',type=int)
    p.add_argument('--pilot',action='store_true')
    args = p.parse_args()
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    specs = list(cases(args.suite))
    if args.pilot:
        specs = [specs[0],specs[-1]]
    reps = args.reps or (N_FLEX if args.suite=='flex' else N_MAIN)
    jobs = [(spec,args.suite,args.data,output,reps) for spec in specs]
    tic = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(run_case, jobs))
    meta = dict(suite=args.suite, specs=specs, reps=reps, workers=args.workers,
                elapsed=time.perf_counter()-tic, base_seed=BASE_SEED)
    (output/'run.json').write_text(json.dumps(meta,indent=2)+'\n')


if __name__ == '__main__':
    main()
