"""Review finding F1 (issue #6): symmetric predictor-vs-design statistics from the main-grid pickles (part 1) and the co-design check from run_codesign.py (part 2).
usage: analyse_symmetry.py -> results/symmetry.csv, results/codesign.csv. Definitions: DESIGN.md section 8 (fixed before the runs).
Source of randomness of every interval: resampling of test organisations (B=1000), the same shared weights as analyse_main.py, so every contrast is paired.
Selection inside the replicate: the 'best-of' gains take the maximum over the alternatives inside each bootstrap replicate."""
import sys, os, pickle, glob
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
from analyse_main import groups_of, load_cond, pooled, boot_weights, metric, ci, RES, OUT, FULLK, SRC
from exp import SELECTORS, PREDICTORS

PF_MULTI = ['ridge', 'knn', 'softimpute', 'factor']                        # drops the naive predictors (mean-shift, mean-regression)
SF_ENG = ['maxvar', 'qr', 'greedyA', 'greedyMI', 'wrapper']                  # drops the naive selectors (random, stratified)
K_CD = [2, 4, 8, 16]; CD_PREDS = ['ridge', 'knn', 'factor']

def spread(Ev, keys):
    v = np.stack([Ev[k] for k in keys]); return v.max(0) - v.min(0)

def best_of(gains):
    """gains: dict name -> vector over (point, boot). Returns the max inside each replicate and the name chosen at the point estimate / share of replicates choosing it."""
    names = list(gains); M = np.stack([gains[n] for n in names]); am = M.argmax(0)
    return M.max(0), names[am[0]], float(np.mean(am[1:] == am[0]))

def load_cd(data):
    fs = [f'{RES}/cd_{data}_lofo_{i}.pkl' for i in range(5)]
    if not all(os.path.exists(f) for f in fs): return None
    pk = [pickle.load(open(f, 'rb')) for f in fs]
    for p in pk:
        for g in p['folds']:
            for r in p['folds'][g]['res'].values(): r['cov'] = None; r['draw_rmse'] = np.zeros(1)
    return pk

def main():
    rows, crow_rows = [], []
    def put(rows, **kw): rows.append(kw)
    for data in ['mteb', 'ollb']:
        for cond, files in groups_of(data).items():
            pk = load_cond(data, files)
            if not pk: continue
            assert len(pk) == len(files), ('incomplete', data, cond)
            G = len(pk[0]['folds']); orgs, P = pooled(pk, G)
            W = boot_weights(len(orgs), seed=int.from_bytes((data + cond).encode(), 'little') % (2 ** 31))       # identical to analyse_main.py
            ks = sorted(set(k[2] for k in P[0]['cfg'])); ks = ks[:-1]; assert FULLK in set(k[2] for k in P[0]['cfg'])
            Ev = {}
            for key in P[0]['cfg']:
                if key[2] != FULLK: Ev[key] = metric(P, W, key)
            for k in ks:
                for s in SELECTORS: assert all((s, p, k) in Ev for p in PREDICTORS), ('unmatched cells', data, cond, s, k)
            def row(k, q, v, detail='', **kw):
                e, lo, hi = ci(v); put(rows, source=SRC[data], cond=cond, k=k, quantity=q, detail=detail, value=e, lo=lo, hi=hi, **kw)
            for k in ks:
                E = lambda s, p: Ev[(s, p, k)]
                ss_all = spread(Ev, [(s, 'factor', k) for s in SELECTORS]); ss_eng = spread(Ev, [(s, 'factor', k) for s in SF_ENG])
                row(k, 'spread_selectors', ss_all, 'family=all7, predictor=factor'); row(k, 'spread_selectors', ss_eng, 'family=engineered5, predictor=factor')
                for s0 in ['random', 'greedyA']:
                    sp_all = spread(Ev, [(s0, p, k) for p in PREDICTORS]); sp_m = spread(Ev, [(s0, p, k) for p in PF_MULTI])
                    row(k, 'spread_predictors', sp_all, f'family=all6, selector={s0}'); row(k, 'spread_predictors', sp_m, f'family=multivariate4, selector={s0}')
                    row(k, 'diff_spread_pred_minus_sel', sp_all - ss_all, f'all6 at {s0} - all7 at factor (>0: predictors spread more)')
                    row(k, 'diff_spread_pred_minus_sel', sp_m - ss_eng, f'multivariate4 at {s0} - engineered5 at factor')
                    if s0 == 'greedyA':                                                  # the old H2 rho (point-and-percentile ratio) and its restricted version
                        row(k, 'ratio_spread_pred_over_sel', sp_all / ss_all, 'all6 at greedyA / all7 at factor (the former H2 rho)')
                        row(k, 'ratio_spread_pred_over_sel', sp_m / ss_eng, 'multivariate4 at greedyA / engineered5 at factor')
                    else:
                        row(k, 'ratio_spread_pred_over_sel', sp_all / ss_all, 'all6 at random / all7 at factor')
                        row(k, 'ratio_spread_pred_over_sel', sp_m / ss_eng, 'multivariate4 at random / engineered5 at factor')
                base = E('random', 'factor')
                gs = {s: base - E(s, 'factor') for s in SELECTORS if s != 'random'}
                gp = {p: base - E('random', p) for p in PREDICTORS if p != 'factor'}
                for s, v in gs.items(): row(k, 'G_sel', v, f'{s}: E(factor,random) - E(factor,{s})')
                for p, v in gp.items(): row(k, 'G_pred', v, f'{p}: E(factor,random) - E({p},random)')
                bs, ns, shs = best_of(gs); bp, npn, shp = best_of(gp)
                row(k, 'G_sel_best', bs, f'best of 6 alternative selectors inside each replicate; chosen at point estimate: {ns} (chosen in {shs:.2f} of replicates)')
                row(k, 'G_pred_best', bp, f'best of 5 alternative predictors inside each replicate; chosen at point estimate: {npn} (chosen in {shp:.2f} of replicates)')
                row(k, 'D_star', bp - bs, 'G_pred_best - G_sel_best (>0: predictor choice matters more)')
                # F1 addendum (paper-repo request, DESIGN.md 8.5): the same switch-one-choice contrast with the predictor held fixed at p (default selector random)
                for p in PF_MULTI:
                    gsp = {s: E('random', p) - E(s, p) for s in SELECTORS if s != 'random'}
                    gpp = {q: E('random', p) - E('random', q) for q in PREDICTORS if q != p}
                    bsp, nsp, shsp = best_of(gsp); bpp, npp, shpp = best_of(gpp)
                    row(k, 'G_sel_best_fixedpred', bsp, f'predictor fixed at {p}; best of 6 alternative selectors inside each replicate; chosen at point estimate: {nsp} ({shsp:.2f})')
                    row(k, 'G_pred_best_fixedpred', bpp, f'selector random; default predictor {p}; best of 5 alternative predictors inside each replicate; chosen: {npp} ({shpp:.2f})')
                    row(k, 'D_star_fixedpred', bpp - bsp, f'default predictor {p}: G_pred_best - G_sel_best (>0: predictor choice matters more)')
                    if p == 'factor': assert np.allclose(bpp - bsp, bp - bs), 'D_star_fixedpred(factor) must equal D_star'
                # other corner: switch from (factor, greedyA)
                gp2 = {p: E('greedyA', 'factor') - E('greedyA', p) for p in PREDICTORS if p != 'factor'}
                bp2, np2, sh2 = best_of(gp2)
                row(k, 'G_pred_best_at_greedyA', bp2, f'best of 5 alternative predictors at greedyA; chosen: {np2} ({sh2:.2f}); E(factor,greedyA) - E(P,greedyA)')
            # ---- part 2: co-design (lofo only)
            if cond == 'lofo':
                cd = load_cd(data)
                if cd is None: print('co-design pickles incomplete for', data); continue
                orgs_cd, Pcd = pooled(cd, G); assert orgs_cd == orgs
                Ecd = {key: metric(Pcd, W, key) for key in Pcd[0]['cfg']}
                def crow(k, p, q, v, detail='', **kw):
                    e, lo, hi = ci(v); put(crow_rows, source=SRC[data], k=k, predictor=p, quantity=q, detail=detail, value=e, lo=lo, hi=hi)
                for k in K_CD:
                    gdes = {}
                    for p in CD_PREDS:
                        e_cd = Ecd[(f'cowrap_{p}', p, k)]
                        for ref in ['random', 'greedyA', 'wrapper']:
                            assert (ref, p, k) in Ev, ('unmatched cell', ref, p, k)
                        crow(k, p, 'E_cowrap', e_cd, 'E(p, cowrap_p)')
                        for ref in ['random', 'greedyA', 'wrapper']:
                            crow(k, p, f'E_{ref}', Ev[(ref, p, k)], f'E(p, {ref})')
                            crow(k, p, f'd_cowrap_vs_{ref}', Ev[(ref, p, k)] - e_cd, f'E(p,{ref}) - E(p,cowrap_p); >0: co-design better')
                        gdes[p] = Ev[('random', p, k)] - e_cd                       # design gain given the scoring predictor p (same predictor on both sides)
                        crow(k, p, 'G_design_given_predictor', gdes[p], 'E(p,random) - E(p,cowrap_p): switch of the selector only, predictor fixed at p')
                    gp = {p: Ev[('random', 'factor', k)] - Ev[('random', p, k)] for p in PREDICTORS if p != 'factor'}
                    bp, npn, shp = best_of(gp); bd, nd, shd = best_of(gdes)
                    crow(k, 'all', 'G_pred_best', bp, f'best of 5 alternative predictors at random (selector fixed); chosen {npn} ({shp:.2f})')
                    crow(k, 'all', 'G_design_best', bd, f'best of 3 co-designed selectors, each with its own predictor fixed (selector switch only); chosen {nd} ({shd:.2f})')
                    crow(k, 'all', 'D_cd', bd - bp, 'G_design_best - G_pred_best (>0: design, tuned to the scoring predictor, matters more than the best predictor switch)')
    pd.DataFrame(rows).to_csv(f'{OUT}/symmetry.csv', index=False)
    if crow_rows: pd.DataFrame(crow_rows).to_csv(f'{OUT}/codesign.csv', index=False)
    print(len(rows), 'symmetry rows;', len(crow_rows), 'codesign rows')

if __name__ == '__main__': main()
