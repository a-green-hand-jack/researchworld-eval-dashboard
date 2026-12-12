"""Fig 2 / C2 data: cost and breadth along the power-mean axis (min ... rho ... mean ... max) and the trimmed-mean axis (mean -> median), per board and unit.
Per axis point: finite share (finite or already first), median/IQR of C1 and C0 over the finite targets (rank >= 2), and per target the monotonicity class of the C1 sequence
with tolerance tol_p = max_t w_pt * eps_t ("one grid epsilon in total effort": eps_t = 1/n_q_t HELM, one item of n_q on Open LLM, see 07_oll_nq.py).
python3 code/scripts/92_rule_axis.py BOARD CASESDIR OUTDIR"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights
board, cdir, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
D = pd.read_parquet(os.path.join(cdir, f'cases_{board}.parquet'))
for c in ('rule_name', 'unit', 'effort_map', 'variant'): D[c] = D[c].astype(str)
D = D[(D.variant == 'base') & (D.effort_map == 'linear') & ((D.cap_fte.isna()) | np.isinf(D.cap_fte)) & (D.target >= 1)]
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); n, m = B.n, B.m
eps = np.array([json.load(open(RES + '/oll_nq.json'))['tasks'][t]['eps_board_points'] for t in OLL_COLS]) if board == 'oll' else B.eps
tg = np.arange(1, n)
rho_axis = D[D.rule.isin(['power_mean', 'mean', 'min', 'max'])][['rule_name', 'rule_param']].drop_duplicates()
rho_axis = rho_axis[~rho_axis.rule_name.isin(['meanz'])].sort_values('rule_param'); rho_axis = rho_axis.drop_duplicates('rule_param')
trim_axis = [('mean', 0.0)] + sorted([(r, p) for r, p in D[D.rule == 'trimmed'][['rule_name', 'rule_param']].drop_duplicates().itertuples(index=False)], key=lambda x: x[1])
rows = []; mono = []
for unit in sorted(D.unit.unique()):
    Du = D[D.unit == unit]
    tol = ((unit_weights(B, unit, tg) * eps[None, :]).max(1)) if unit in ('raw', 'sd', 'hr') else None
    for axis, pts in (('rho', [(r, x) for r, x in zip(rho_axis.rule_name, rho_axis.rule_param)]), ('trim', trim_axis)):
        M = {}; Bk = {}; keep = []
        for r, x in pts:
            g = Du[Du.rule_name == r]
            if len(g) < n - 1: continue
            g = g.set_index('target').loc[tg]; M[r] = g.C1.values; Bk[r] = g.C0.values; keep.append((r, x))
        if len(keep) < 3: continue
        for r, x in keep:
            c, b = M[r], Bk[r]; fin = np.isfinite(c)
            rows.append(dict(board=board, axis=axis, unit=unit, rule=r, x=x, n_targets=n - 1, finite_share=float(fin.mean()), already_first=int((c == 0).sum()),
                             C1_median=np.median(c[fin]), C1_q25=np.percentile(c[fin], 25), C1_q75=np.percentile(c[fin], 75),
                             C0_median=np.median(b[fin]), C0_q25=np.percentile(b[fin], 25), C0_q75=np.percentile(b[fin], 75), show=bool(fin.mean() > 0.5)))
        A = np.stack([M[r] for r, _ in keep], 1); ok = np.isfinite(A).all(1); A = A[ok]; t_ = tol[ok] if tol is not None else np.full(ok.sum(), 1e-9)
        d = np.diff(A, axis=1); up = (d >= -t_[:, None]).all(1); dn = (d <= t_[:, None]).all(1)
        pk = A.argmax(1); uni = np.array([(np.diff(a[:p + 1]) >= -t).all() and (np.diff(a[p:]) <= t).all() for a, p, t in zip(A, pk, t_)])
        vk = np.array([(np.diff(a[:p + 1]) <= t).all() and (np.diff(a[p:]) >= -t).all() for a, p, t in zip(A, A.argmin(1), t_)])    # valley-shaped (decreasing then increasing)
        mono.append(dict(board=board, axis=axis, unit=unit, n_points=len(keep), n_targets_all_finite=int(ok.sum()), share_all_finite=float(ok.mean()), tol_median=float(np.median(t_)),
                         share_nondecreasing=float(up.mean()), share_nonincreasing=float(dn.mean()), share_monotone=float((up | dn).mean()), share_nonmonotone=float(1 - (up | dn).mean()),
                         share_unimodal_peak=float(uni.mean()), share_valley=float(vk.mean()), share_neither=float(1 - (uni | vk | up | dn).mean()),
                         peak_x_median=float(np.median([keep[p][1] for p in pk])) if axis == 'rho' else np.nan, points=','.join(r for r, _ in keep)))
pd.DataFrame(rows).to_csv(os.path.join(out, f'rule_axis_grid_{board}.csv'), index=False); pd.DataFrame(mono).to_csv(os.path.join(out, f'rule_axis_monotone_{board}.csv'), index=False)
print(board, len(rows), 'axis points', len(mono), 'sequences')
