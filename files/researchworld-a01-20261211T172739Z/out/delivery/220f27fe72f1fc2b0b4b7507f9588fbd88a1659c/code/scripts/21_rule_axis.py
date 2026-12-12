"""C2: cost along the rule axes.  rho-axis (min, pm-8..pm0.5, mean, [Open LLM only: pm1.5..pm8, max]) and the trimmed-mean axis (mean -> median).
Per unit: median and IQR of breadth and cost over targets (ranks 2+), and the share of targets whose cost sequence is monotone on each segment.
python3 code/scripts/21_rule_axis.py BOARD RESDIR OUTDIR"""
import sys, os, glob, numpy as np, pandas as pd
board, res, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True); TOL = 1e-9
C = {}; Br = {}
for fz in sorted(glob.glob(os.path.join(res, f'score_{board}*.npz'))):
    z = np.load(fz)
    for k in z.files:
        p = k.split('|')
        if len(p) == 3 and p[2] == 'cost': C[(p[0], p[1])] = z[k].astype(float); Br[(p[0], p[1])] = (z[f'{p[0]}|{p[1]}|delta'] > TOL).sum(1)
rho_name = {'min': -np.inf, 'mean': 1.0, 'max': np.inf}
def rho_of(r): return rho_name[r] if r in rho_name else float(r[2:])
rho_rules = sorted({r for r, _ in C if r in rho_name or r.startswith('pm')}, key=rho_of)
m = {'oll': 6, 'helm': 57}[board]
trim_rules = sorted({r for r, _ in C if r.startswith('trim')}, key=lambda r: int(r[4:])); trim_rules = ['mean'] + trim_rules
rows = []
for unit in ('raw', 'sd', 'hr'):
    for axis, rules in (('rho', rho_rules), ('trim', trim_rules)):
        rules = [r for r in rules if (r, unit) in C]
        if len(rules) < 3: continue
        M = np.stack([C[(r, unit)][1:] for r in rules], 1); Bm = np.stack([Br[(r, unit)][1:] for r in rules], 1)
        for j, r in enumerate(rules):
            q = np.percentile(M[:, j], [25, 50, 75]); qb = np.percentile(Bm[:, j], [25, 50, 75])
            rows.append(dict(board=board, axis=axis, unit=unit, rule=r, x=(rho_of(r) if axis == 'rho' else (0 if r == 'mean' else int(r[4:]))), cost_q25=q[0], cost_median=q[1], cost_q75=q[2],
                             breadth_q25=qb[0], breadth_median=qb[1], breadth_q75=qb[2], n=len(M)))
        i_mean = rules.index('mean'); d = np.diff(M, axis=1); sc = np.abs(M).max(1, keepdims=True) * 1e-9 + 1e-12
        if axis == 'rho':
            seg = {'min->mean': slice(0, i_mean + 1), 'mean->max': slice(i_mean, len(rules))}
            for nm, sl in seg.items():
                dd = np.diff(M[:, sl], axis=1)
                if dd.shape[1] == 0: continue
                inc = (dd >= -sc).all(1); dec = (dd <= sc).all(1)
                rows.append(dict(board=board, axis=axis, unit=unit, rule=f'segment {nm}', x=np.nan, share_nondecreasing=inc.mean(), share_nonincreasing=dec.mean(), share_nonmonotone=1 - (inc | dec).mean(), n=len(M)))
            dd = np.diff(M, axis=1); pk = M.argmax(1)
            rows.append(dict(board=board, axis=axis, unit=unit, rule='peak location (median x)', x=float(np.median([rho_of(rules[k]) for k in pk])),
                             share_unimodal=float(np.mean([(np.diff(M[i, :pk[i] + 1]) >= -sc[i]).all() and (np.diff(M[i, pk[i]:]) <= sc[i]).all() for i in range(len(M))])), n=len(M)))
        else:
            inc = (d >= -sc).all(1); dec = (d <= sc).all(1)
            rows.append(dict(board=board, axis=axis, unit=unit, rule='segment mean->median', x=np.nan, share_nondecreasing=inc.mean(), share_nonincreasing=dec.mean(), share_nonmonotone=1 - (inc | dec).mean(), n=len(M)))
pd.DataFrame(rows).to_csv(os.path.join(out, f'rule_axis_{board}.csv'), index=False); print('written', len(rows))
