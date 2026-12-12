"""Summaries with family-clustered bootstrap from aggregate.py output.
usage: python -m src.summarize AGG_DIR OUT_DIR [--B 1000] [--reps-prefix rand]"""
import sys, os, argparse, json
import numpy as np, pandas as pd

ap = argparse.ArgumentParser(); ap.add_argument('agg'); ap.add_argument('out'); ap.add_argument('--B', type=int, default=1000)
ap.add_argument('--prefix', default='rand'); a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
E = pd.read_parquet(os.path.join(a.agg, 'errors.parquet'))
Law = pd.read_parquet(os.path.join(a.agg, 'law.parquet'))
E = E[E.rep.str.startswith(a.prefix)]
Law = Law[Law.rep.str.startswith(a.prefix)]
rng = np.random.default_rng(0)
EPS = (0.05, 0.1, 0.2)


def cluster_tables(E, value):
    """Mean over (rep, draw) per (group, model, sel, arm, k); then per-group sums/counts for bootstrap."""
    m = E.groupby(['group', 'model', 'sel', 'arm', 'k'], observed=True)[value].mean().reset_index()
    g = m.groupby(['group', 'sel', 'arm', 'k'], observed=True)[value].agg(['sum', 'count']).reset_index()
    return m, g


def boot_curves(g, B):
    keys = g[['sel', 'arm', 'k']].drop_duplicates().sort_values(['sel', 'arm', 'k']).reset_index(drop=True)
    groups = sorted(g.group.unique()); gi = {x: i for i, x in enumerate(groups)}
    S = np.zeros((len(groups), len(keys))); C = np.zeros_like(S)
    kid = {(r.sel, r.arm, r.k): i for i, r in enumerate(keys.itertuples())}
    for r in g.itertuples():
        S[gi[r.group], kid[(r.sel, r.arm, r.k)]] = r.sum; C[gi[r.group], kid[(r.sel, r.arm, r.k)]] = r.count
    pt = S.sum(0) / C.sum(0)
    idx = rng.integers(0, len(groups), (B, len(groups)))
    bs = np.stack([S[i].sum(0) / np.maximum(C[i].sum(0), 1) for i in idx])
    return keys, pt, bs, S, C, groups


from src.rules import first_k


# ---- 1. error(k) curves, per-benchmark MSE (z) and raw, aggregate error
out = {}
for value in ['mse_z', 'mse_raw']:
    m, g = cluster_tables(E, value)
    keys, pt, bs, S, C, groups = boot_curves(g, a.B)
    keys['mean'] = pt; keys['lo'] = np.percentile(bs, 2.5, axis=0); keys['hi'] = np.percentile(bs, 97.5, axis=0)
    keys.to_csv(os.path.join(a.out, f'curve_{value}.csv'), index=False)
    out[value] = (keys, bs)
# aggregate: mean squared error of the predicted mean over T
E['agg2_z'] = E.agg_z ** 2; E['agg2_raw'] = E.agg_raw ** 2
for value in ['agg2_z', 'agg2_raw']:
    m, g = cluster_tables(E, value)
    keys, pt, bs, S, C, groups = boot_curves(g, a.B)
    keys['mean'] = pt; keys['lo'] = np.percentile(bs, 2.5, axis=0); keys['hi'] = np.percentile(bs, 97.5, axis=0)
    keys.to_csv(os.path.join(a.out, f'curve_{value}.csv'), index=False)
    out[value] = (keys, bs)

# ---- 2. k*: realised vs predicted. F = mean over folds/reps of history-estimated floor.
F = Law.F.mean(); Fagg = Law.Fagg.mean()
pred = Law.groupby('k')[['rand', 'greedy', 'randagg', 'greedyagg']].mean().reset_index()
pred['F'] = F; pred['Fagg'] = Fagg
pred.to_csv(os.path.join(a.out, 'law_pred_curve.csv'), index=False)
rows = []
for value, floor, predcols in [('mse_z', F, {'random': 'rand', 'greedyA': 'greedy'}), ('agg2_z', Fagg, {'random': 'randagg', 'greedyA': 'greedyagg'})]:
    keys, bs = out[value]
    for sel in ['random', 'greedyA', 'highvar', 'qr', 'wrapper']:
        for arm in ['ppca', 'softimp', 'ridge', 'offset']:
            sub = keys[(keys.sel == sel) & (keys.arm == arm)].sort_values('k')
            if sub.empty: continue
            ii = sub.index.values; ks = sub.k.values
            ftypes = ('F_hist', 'plateau') + (('F_cal',) if sel in predcols else ())
            for ftype in ftypes:
                for eps in EPS:
                    # F_hist: floor estimated from the history (in-sample psi); plateau: the arm's own error at the largest k (+ its bootstrap draw)
                    if ftype == 'F_cal':
                        # post hoc: floor calibrated so that the law's excess at the largest k matches the realised error there (one fitted constant)
                        ex = pred[predcols[sel]].values; ex_at = float(ex[pred.k.values == ks[-1]][0]) if (pred.k.values == ks[-1]).any() else float(ex[-1])
                        fl = float(sub['mean'].values[-1]) - ex_at
                        flb = [bs[b][ii][-1] - ex_at for b in range(len(bs))]
                    elif ftype == 'plateau':
                        fl = float(sub['mean'].values[-1]); flb = [bs[b][ii][-1] for b in range(len(bs))]
                    else:
                        fl = floor; flb = [floor] * len(bs)
                    thr = (1 + eps) * fl
                    kr = first_k(ks, sub['mean'].values, thr)
                    kb = np.array([first_k(ks, bs[b][ii], (1 + eps) * flb[b]) for b in range(len(bs))])
                    kp = np.nan
                    if sel in predcols:
                        pc = pred[predcols[sel]].values + (F if value == 'mse_z' else Fagg) if ftype == 'F_hist' else pred[predcols[sel]].values + fl
                        kp = first_k(pred.k.values, pc, thr)
                    # percentile interval over ALL resamples, a resample without a crossing counts as k = +inf: a bound that falls in the not-reached mass is NaN
                    kbi = np.where(np.isnan(kb), np.inf, kb)
                    klo, khi = (float(np.percentile(kbi, q, method='lower' if q < 50 else 'higher')) for q in (2.5, 97.5))
                    rows.append(dict(metric=value, sel=sel, arm=arm, eps=eps, floor_type=ftype, k_real=kr, k_lo=klo if np.isfinite(klo) else np.nan,
                                     k_hi=khi if np.isfinite(khi) else np.nan, frac_not_reached=float(np.isnan(kb).mean()),
                                     k_pred=kp, floor=fl, E_at_kmax=float(sub['mean'].values[-1])))
pd.DataFrame(rows).to_csv(os.path.join(a.out, 'kstar.csv'), index=False)

# ---- 3. selection x inference decomposition per k (within (model) blocks), and paired differences
m_all = E.groupby(['group', 'model', 'sel', 'arm', 'k'], observed=True).mse_z.mean().reset_index()
def decompose(m):
    dec = []
    for k, d in m.groupby('k'):
        p = d.pivot_table(index=['group', 'model'], columns=['sel', 'arm'], values='mse_z')
        p = p.dropna()
        if p.empty: continue
        Y = p.values; n, c = Y.shape
        cols = p.columns
        sels = sorted({s for s, _ in cols}); arms = sorted({r for _, r in cols})
        A = np.array([[s == x for s in sels] for x in [s for s, _ in cols]]).astype(float) if False else None
        sel_of = np.array([sels.index(s) for s, _ in cols]); arm_of = np.array([arms.index(r) for _, r in cols])
        Yc = Y - Y.mean(1, keepdims=True)                      # remove model effect (blocking)
        grand = Yc.mean()
        tot = ((Yc - grand) ** 2).sum()
        sel_means = np.array([Yc[:, sel_of == i].mean() for i in range(len(sels))]); arm_means = np.array([Yc[:, arm_of == i].mean() for i in range(len(arms))])
        ss_sel = sum(((sel_of == i).sum() * n) * (sel_means[i] - grand) ** 2 for i in range(len(sels)))
        ss_arm = sum(((arm_of == i).sum() * n) * (arm_means[i] - grand) ** 2 for i in range(len(arms)))
        cell = Yc.mean(0)
        ss_cell = n * ((cell - grand) ** 2).sum()
        dec.append(dict(k=k, n_models=n, share_selection=ss_sel / tot, share_inference=ss_arm / tot, share_interaction=(ss_cell - ss_sel - ss_arm) / tot,
                        share_residual=(tot - ss_cell) / tot, cellshare_selection=ss_sel / ss_cell, cellshare_inference=ss_arm / ss_cell, cellshare_interaction=(ss_cell - ss_sel - ss_arm) / ss_cell, arm_means=dict(zip(arms, arm_means.tolist())), sel_means=dict(zip(sels, sel_means.tolist()))))


    return pd.DataFrame(dec)

# primary: the four stable arms; the OLS-on-factors arms blow up near k ~ r+1 and would dominate the variance, so they get their own table
m = m_all[m_all.arm.isin(['offset', 'ridge', 'softimp', 'ppca'])]
decompose(m).to_csv(os.path.join(a.out, 'decomposition.csv'), index=False)
decompose(m_all[m_all.arm.isin(['offset', 'ridge', 'softimp', 'ppca', 'olsfac'])]).to_csv(os.path.join(a.out, 'decomposition_with_olsfac.csv'), index=False)
# robustness of the factorial result to the arm set: only the three model-based arms (no column-mean + offset)
decompose(m_all[m_all.arm.isin(['ridge', 'softimp', 'ppca'])]).to_csv(os.path.join(a.out, 'decomposition_model_arms.csv'), index=False)
m = m_all[m_all.arm.isin(['offset', 'ridge', 'softimp', 'ppca', 'olsfac'])]

# paired differences with clustered bootstrap
def paired(d, ka, kb):
    A = d[(d.sel == ka[0]) & (d.arm == ka[1])].set_index(['group', 'model', 'k']).mse_z
    B = d[(d.sel == kb[0]) & (d.arm == kb[1])].set_index(['group', 'model', 'k']).mse_z
    return (A - B).dropna().reset_index()
pairs = {'random-vs-greedyA|ppca': (('random', 'ppca'), ('greedyA', 'ppca')),
         'random-vs-qr|ppca': (('random', 'ppca'), ('qr', 'ppca')),
         'random-vs-wrapper|ppca': (('random', 'ppca'), ('wrapper', 'ppca')),
         'random-vs-highvar|ppca': (('random', 'ppca'), ('highvar', 'ppca')),
         'ridge-vs-ppca|random': (('random', 'ridge'), ('random', 'ppca')),
         'softimp-vs-ppca|random': (('random', 'softimp'), ('random', 'ppca')),
         'offset-vs-ppca|random': (('random', 'offset'), ('random', 'ppca')),
         'olsfac-vs-ppca|random': (('random', 'olsfac'), ('random', 'ppca')),
         'ridge-vs-ppca|greedyA': (('greedyA', 'ridge'), ('greedyA', 'ppca')),
         'greedyA+ridge-vs-random+ppca': (('greedyA', 'ridge'), ('random', 'ppca'))}
prow = []
for name, (ka, kb) in pairs.items():
    D = paired(m, ka, kb)
    for k, d in D.groupby('k'):
        g = d.groupby('group').mse_z.agg(['sum', 'count'])
        S_, C_ = g['sum'].values, g['count'].values
        idx = rng.integers(0, len(g), (a.B, len(g)))
        bs = np.array([S_[i].sum() / C_[i].sum() for i in idx])
        prow.append(dict(pair=name, k=k, diff=S_.sum() / C_.sum(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), n=int(C_.sum())))
pd.DataFrame(prow).to_csv(os.path.join(a.out, 'paired.csv'), index=False)

# ---- 4. coverage and width (FA arm, 90% nominal), per selector
c = E[E.arm == 'ppca'].groupby(['group', 'model', 'sel', 'k'], observed=True)[['cover90', 'width90']].mean().reset_index()
cg = c.groupby(['sel', 'k'], observed=True)[['cover90', 'width90']].mean().reset_index()
cg.to_csv(os.path.join(a.out, 'coverage.csv'), index=False)

# ---- 4b. unit-influence check: per-model mean errors; median over models, mean without the most influential model
pm = E.groupby(['model', 'sel', 'arm', 'k'], observed=True).mse_z.mean().reset_index()
rr = []
for (sel, arm, k), d in pm.groupby(['sel', 'arm', 'k'], observed=True):
    v = d.mse_z.values; n = len(v); tot = v.sum(); top = int(np.argmax(v))
    rr.append(dict(sel=sel, arm=arm, k=k, n_models=n, mean=tot / n, median=float(np.median(v)), mean_wo_top=(tot - v[top]) / (n - 1),
                   top_model=d.model.values[top], top_share_of_sum=v[top] / tot, trimmed10=float(np.sort(v)[:int(np.ceil(.9 * n))].mean())))
pd.DataFrame(rr).to_csv(os.path.join(a.out, 'influence.csv'), index=False)

# ---- 5. rank agreement
tp = os.path.join(a.agg, 'tau.parquet')
if os.path.exists(tp):
    T = pd.read_parquet(tp); T = T[T.rep.str.startswith(a.prefix)]
    T.groupby(['sel', 'arm', 'k']).tau.agg(['mean', 'std', 'count']).reset_index().to_csv(os.path.join(a.out, 'tau.csv'), index=False)
print('done', a.out)
