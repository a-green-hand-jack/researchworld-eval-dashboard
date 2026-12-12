"""Collect the history-only k_q results (src/kcv_real.py, src/kcv_sim.py) into results/: kcv_real_curve.csv, kcv_real_kq.csv, kcv_vs_outer.csv.
usage: python -m src.export_kcv OUT_DIR REAL_DIR SUM_DIR NAME=SUMNAME [NAME=SUMNAME ...]
kcv_vs_outer: the history-only curve against the realised outer-fold curve (random S, PPCA, z units; summary run SUMNAME), and the realised k_q read from the outer curve
(first k with outer(k) <= (1 - q) outer_colmean) against the history-only interval."""
import sys, os
import numpy as np, pandas as pd
from . import kcv


def main():
    out, real, summ = sys.argv[1:4]; pairs = [a.split('=') for a in sys.argv[4:]]
    cs, ks_, vs = [], [], []
    for name, sname in pairs:
        f = os.path.join(real, name + '_curve.csv')
        if not os.path.exists(f): print('skip', name); continue
        c = pd.read_csv(f); k = pd.read_csv(os.path.join(real, name + '_kq.csv'))
        cs.append(c.assign(matrix=name)); ks_.append(k.assign(matrix=name))
        sd = os.path.join(summ, sname, 'curve_mse_z.csv')
        if not os.path.exists(sd): continue
        o = pd.read_csv(sd); o = o[o.sel == 'random']
        pp = o[o.arm == 'ppca'].set_index('k'); cm = o[o.arm == 'colmean'].set_index('k')['mean'].mean()
        for _, r in c.iterrows():
            if r.k in pp.index: vs.append(dict(matrix=name, kind='curve', k=r.k, inner=r.err, inner_lo=r.lo, inner_hi=r.hi, outer=pp.loc[r.k, 'mean'], outer_lo=pp.loc[r.k, 'lo'], outer_hi=pp.loc[r.k, 'hi'], E0_inner=r.E0, E0_outer=cm))
        kk = [k_ for k_ in c.k if k_ in pp.index]
        for _, r in k.iterrows():
            ko = kcv.kq_of(kk, pp.loc[kk, 'mean'].values, cm, [r.q])[0]
            inside = (r.lo <= ko <= (np.inf if np.isnan(r.hi) else r.hi)) if not np.isnan(ko) else bool(np.isnan(r.hi))
            vs.append(dict(matrix=name, kind='kq', q=r.q, k_inner=r.k, lo=r.lo, hi=r.hi, k_outer=ko, outer_inside_inner_interval=inside))
    pd.concat(cs).to_csv(os.path.join(out, 'kcv_real_curve.csv'), index=False); pd.concat(ks_).to_csv(os.path.join(out, 'kcv_real_kq.csv'), index=False)
    pd.DataFrame(vs).to_csv(os.path.join(out, 'kcv_vs_outer.csv'), index=False)


if __name__ == '__main__':
    main()
