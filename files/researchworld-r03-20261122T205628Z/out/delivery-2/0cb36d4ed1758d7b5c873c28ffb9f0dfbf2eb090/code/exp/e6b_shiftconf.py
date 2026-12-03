"""E6b / H4': shift-matched split-conformal calibration (idea-repo H4'), history rows only.
Same splits, proper-train fit, selection order and test models as exp/e6_shift.py (identical rng stream), selector greedyA + FA only.
Calibration residuals of the existing rule (random 25% of the history, scored by the proper-train fit) are kept as `*_old`; new calibration:
  temporal: forward chaining inside the history (date order): fit on the first 50% -> score the next 25%; fit on the first 75% -> score the last 25%
            (`fc`: equal weights; `fcw`: the later block has weight 2, recency weighting as in Barber et al. 2023, test weight = 2).
  family  : leave-family-out inside the history: history families split into 4 folds, fit on the others, score the held-out fold (`lfo`).
Sub-fit residuals use the selection S of the final fit, are expressed in raw units and divided by the standardiser of the final (proper-train) fit.
usage: python exp/e6b_shiftconf.py SETTING OUT [--rep R] -> OUT/e6b_SETTING_repR.parquet ; rows: (split, fold, k)"""
import sys, os, argparse, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
import numpy as np, pandas as pd
from settings import mteb_setting, llm_setting
from infer import Ctx, GaussPred
import fa as FA, bselect as SEL
from mteb_matrix import load_long

ap = argparse.ArgumentParser()
ap.add_argument('setting'); ap.add_argument('out'); ap.add_argument('--rep', type=int, default=0)
ap.add_argument('--kgrid', default='1,2,3,4,5,6,8,10,12,15,20,30,40'); ap.add_argument('--alpha', type=float, default=0.1)
ap.add_argument('--max_models', type=int, default=0)
a = ap.parse_args()
LLM = a.setting in ('OLMB40', 'HELMMMLU', 'HELMLITE', 'OLMB6', 'LIVEBENCH')
s = llm_setting(a.setting) if LLM else mteb_setting(a.setting)
if LLM and a.max_models and len(s['X']) > a.max_models:
    M0 = len(s['X'])
    sub = np.sort(np.random.default_rng([a.rep, 5]).choice(len(s['X']), a.max_models, replace=False))
    s = {k: (v[sub] if isinstance(v, np.ndarray) and v.ndim >= 1 and len(v) == len(s['X']) else v) for k, v in s.items()}
    s['models'] = [s['models'][i] for i in sub]
    for k_ in ('groups', 'date'):                # the filter above skips Arrow arrays: subset those still at full length
        if len(s[k_]) == M0: s[k_] = np.asarray(s[k_])[sub]
X, obs = s['X'], s['obs']; M, N = X.shape
if LLM:
    date = s['date']; fam = np.asarray(s['groups'])
else:
    meta = pd.read_parquet('data/mteb_models.parquet'); prim = load_long()[['model', 'revision']].drop_duplicates()
    meta = prim.merge(meta, on=['model', 'revision'], how='left').set_index('model').loc[s['models']]
    date = pd.to_datetime(meta.release_date, errors='coerce').values.astype('datetime64[D]').astype(float)
    fam = np.array([m.split('__')[0] for m in s['models']])
rng = np.random.default_rng([a.rep, 77])
kgrid = [int(x) for x in a.kgrid.split(',')]
dense = obs.all()


def splits():
    perm = rng.permutation(M)
    for i, te in enumerate(np.array_split(perm, 5)):
        yield 'random', i, te
    ok = np.where(~np.isnan(date))[0]; o = ok[np.argsort(date[ok], kind='stable')]
    blocks = np.array_split(o, 5)
    for i in range(1, 5):                        # forward chaining: test block i, history = earlier blocks only
        yield 'temporal', i, blocks[i], np.concatenate(blocks[:i])
    fams = rng.permutation(np.unique(fam)); fold_of = {f: i % 5 for i, f in enumerate(fams)}
    fo = np.array([fold_of[f] for f in fam])
    for i in range(5):
        yield 'family', i, np.where(fo == i)[0]


rows = []
z = 1.6449


def wq(scores, w, level, w_new):
    """weighted split-conformal quantile (Barber et al. 2023): the test point carries weight w_new at +inf; equal weights give the usual split-conformal quantile."""
    o = np.argsort(scores, kind='stable'); sc, ww = scores[o], w[o]
    cw = np.cumsum(ww) / (ww.sum() + w_new)
    i = np.searchsorted(cw, level)
    return float(sc[i]) if i < len(sc) else float(np.inf)


def sub_scores(train, held, order_, ctx, keep, ks, fi):
    """per k: (per-model RMSE array, pooled |e| array) of the held models under a fit on `train` (selection order_ of the final fit)."""
    sc = Ctx(X[np.ix_(train, keep)], obs[np.ix_(train, keep)], rank_nfold=3, seed=fi,
             ranks=tuple(r for r in ((0, 1, 2, 3, 4, 6, 8, 12) if dense else (0, 1, 2, 3, 4, 6)) if r <= max(1, len(keep) // 2)))
    Xh = X[np.ix_(held, keep)]; Oh = obs[np.ix_(held, keep)]
    Zs = (Xh - sc.m) / sc.sd
    out = {}
    for k in ks:
        rm, ab = [], []
        for i in range(len(held)):
            S = order_[:k]; S = S[Oh[i, S]]
            T = np.setdiff1d(np.where(Oh[i])[0], S)
            if len(T) < 3: continue
            yh = FA.predict_fa(sc.par, S, Zs[i, S][None, :])[0] * sc.sd + sc.m
            e = (yh[T] - Xh[i, T]) / ctx.sd[T]
            rm.append(np.sqrt((e ** 2).mean())); ab.append(np.abs(e))
        out[k] = (np.array(rm), np.concatenate(ab) if ab else np.array([]))
    return out


for sp in splits():
    typ, fi, te = sp[:3]
    hist = sp[3] if len(sp) > 3 else np.setdiff1d(np.arange(M), te)
    if typ == 'family':
        hist = np.setdiff1d(np.arange(M), te)
    if len(te) < 5 or len(hist) < 25:
        continue
    h = rng.permutation(hist); ncal = max(len(h) // 4, 8); cal, pt = h[:ncal], h[ncal:]
    if typ == 'random':
        continue
    keep = np.where(obs[pt].sum(0) >= 15)[0]
    ctx = Ctx(X[np.ix_(pt, keep)], obs[np.ix_(pt, keep)], rank_nfold=3, seed=fi,
              ranks=tuple(r for r in ((0, 1, 2, 3, 4, 6, 8, 12) if dense else (0, 1, 2, 3, 4, 6)) if r <= max(1, len(keep) // 2)))
    Z = lambda rows_: (X[np.ix_(rows_, keep)] - ctx.m) / ctx.sd
    Xc_, Xt_ = Z(cal), Z(te); Oc, Ot = obs[np.ix_(cal, keep)], obs[np.ix_(te, keep)]
    cands = np.arange(len(keep))
    order = SEL.greedy_design(ctx.par, cands, max(kgrid), 'A_all')
    # shift-matched calibration blocks (history rows only)
    blocks = []                                   # list of (train idx, held idx, weight)
    if typ == 'temporal':
        n = len(hist)
        blocks = [(hist[:n // 2], hist[n // 2:3 * n // 4], 1.0), (hist[:3 * n // 4], hist[3 * n // 4:], 2.0)]
    else:
        fr = np.random.default_rng([a.rep, fi, 99]); fh = fr.permutation(np.unique(fam[hist]))
        fid = {f: i % 4 for i, f in enumerate(fh)}; ff = np.array([fid[f] for f in fam[hist]])
        blocks = [(hist[ff != j], hist[ff == j], 1.0) for j in range(4) if (ff == j).sum() >= 3 and (ff != j).sum() >= 25]
    SC = [sub_scores(tr, hd, order, ctx, keep, kgrid, fi) for tr, hd, _ in blocks]
    for k in kgrid:
        def evaluate(Xs_, Os_):
            rm, res, var = [], [], []
            for i in range(len(Xs_)):
                S = order[:k]; S = S[Os_[i, S]]
                T = np.setdiff1d(np.where(Os_[i])[0], S)
                if len(T) < 3: continue
                yh = FA.predict_fa(ctx.par, S, Xs_[i, S][None, :])[0]; v = FA.predicted_mse(ctx.par, S, np.arange(len(keep)))
                e = yh[T] - Xs_[i, T]
                rm.append(np.sqrt((e ** 2).mean())); res.append(np.abs(e)); var.append(np.sqrt(v[T]))
            return np.array(rm), res, var
        rmc, resc, varc = evaluate(Xc_, Oc); rmt, rest, vart = evaluate(Xt_, Ot)
        if len(rmc) == 0 or len(rmt) == 0: continue
        pooled_t = np.concatenate(rest); sdt = np.concatenate(vart)
        pooled_c = np.concatenate(resc)
        row = dict(setting=a.setting, split=typ, fold=fi, selector='greedyA', method='fa', k=k, n_cal_old=len(rmc), n_test=len(rmt),
                   pred_rmse=float(np.sqrt(np.mean(np.concatenate([v ** 2 for v in varc])))),
                   test_rmse_mean=float(rmt.mean()), test_rmse_k0=float(np.mean([np.sqrt((Xt_[i, Ot[i]] ** 2).mean()) for i in range(len(te)) if Ot[i].sum() > 0])),
                   cov_gauss=float((pooled_t <= z * sdt).mean()), width_gauss=float((z * sdt).mean()),
                   frac_models_below={str(e): float((rmt <= e).mean()) for e in (0.4, 0.5, 0.6, 0.7)})
        # old: random calibration block (as in E6)
        rules = {'old': (rmc, pooled_c, np.ones(len(rmc)), np.ones(len(pooled_c)), 1.0)}
        parts = [(SC[b][k], blocks[b][2]) for b in range(len(blocks)) if len(SC[b][k][0])]
        if parts:
            rm_n = np.concatenate([p[0][0] for p in parts]); ab_n = np.concatenate([p[0][1] for p in parts])
            nm = 'fc' if typ == 'temporal' else 'lfo'
            rules[nm] = (rm_n, ab_n, np.ones(len(rm_n)), np.ones(len(ab_n)), 1.0)
            if typ == 'temporal':
                wm = np.concatenate([np.full(len(p[0][0]), p[1]) for p in parts])
                wa = np.concatenate([np.full(len(p[0][1]), p[1]) for p in parts])
                rules['fcw'] = (rm_n, ab_n, wm, wa, 2.0)
        for nm, (rm_, ab_, wm_, wa_, wn) in rules.items():
            qm = wq(rm_, wm_, 0.9, wn); qa = wq(ab_, wa_, 0.9, wn)
            row.update({f'q_model_{nm}': qm, f'q_tgt_{nm}': qa, f'cov_conf_{nm}': float((pooled_t <= qa).mean()), f'cov_model_conf_{nm}': float((rmt <= qm).mean()),
                        f'cal_rmse_mean_{nm}': float(np.average(rm_, weights=wm_)), f'n_cal_{nm}': len(rm_)})
        rows.append(row)
    print(typ, fi, 'r=', ctx.r, flush=True)
os.makedirs(a.out, exist_ok=True)
df = pd.DataFrame(rows); df['frac_models_below'] = df.frac_models_below.map(json.dumps)
df.to_parquet(f"{a.out}/e6b_{a.setting}_rep{a.rep}.parquet")
