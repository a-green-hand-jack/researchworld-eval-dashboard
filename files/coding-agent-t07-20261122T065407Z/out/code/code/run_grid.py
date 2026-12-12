"""Run one (benchmark, split) task: tune hyper-parameters on source models only, then evaluate all methods.
Usage: python run_grid.py OUTDIR BENCH KIND REP   (or --all with joblib parallelism, see launch.py)"""
import sys, os, json, time, hashlib
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bp import *
from bp import _theta_map

NS_ = NS
R_MAIN, R_ANCHOR = 20, 10
D_GRID = [2, 4, 8]
PEN_T_GRID = [1.0, 0.1, 0.01]
PEN_CAL_GRID = [0.3, 3.0, 30.0]


def inner_split(Ysrc, names_src, kind, bench):
    """Split of the SOURCE models mimicking the outer split kind (used only for hyper-parameter selection)."""
    M = Ysrc.shape[0]
    acc = Ysrc.mean(1)
    order = np.argsort(acc, kind='stable')
    if kind == 'random':
        tgt = rng_of('inner', bench, kind, M).permutation(M)[:max(8, int(round(0.2 * M)))]
    elif kind == 'family' and names_src is not None:
        fam = np.array([family_of(n) for n in names_src]); uf = np.unique(fam)
        pick = rng_of('inner', bench, kind, M).permutation(len(uf))
        tgt = []
        for f in uf[pick]:
            tgt += list(np.where(fam == f)[0])
            if len(tgt) >= 0.2 * M:
                break
        tgt = np.array(tgt)
    elif kind.startswith('top'):
        q = {'top50': 0.5, 'top20': 0.2, 'top10': 0.1}[kind]
        tgt = order[-max(8, int(round(q * M))):]
    elif kind == 'bottom20':
        tgt = order[:max(8, int(round(0.2 * M)))]
    else:
        tgt = rng_of('inner', bench, kind, M).permutation(M)[:max(8, int(round(0.2 * M)))]
    tgt = np.sort(tgt)
    return np.setdiff1d(np.arange(M), tgt), tgt


def tune(Ysrc, names_src, kind, bench, log):
    """Select IRT dimension d, pen_t (p-IRT/SAME prior), pen_cal (CAL ridge), and the gp-IRT bias constant b2,
    using only source models.  Criterion: MAE of the estimate at n=50 (R=10 SRS draws) on inner target models."""
    N = Ysrc.shape[1]
    isrc, itgt = inner_split(Ysrc, names_src, kind, bench)
    Yi, Yt = Ysrc[isrc], Ysrc[itgt]; true = Yt.mean(1)
    n = min(50, N // 4)
    rg = rng_of('tune', bench, kind, Ysrc.shape[0])
    idx, om = design_srs(N, n, 10, rg)
    ys = Yt[:, idx].transpose(1, 0, 2)
    best = None
    table = []
    for d in D_GRID:
        irt = fit_mirt(Yi, d, seed=seed_of('irtfit', bench, kind, d) % 2 ** 31)
        # same (SAME-oof) over pen_t grid, p-IRT over pen_t grid, CAL over pen_cal grid
        res = {}
        for pt in PEN_T_GRID:
            res[('pirt', pt)] = np.abs(est_pirt(ys, idx=idx, om=om, irt=dict(irt, lam_t=pt), N=N) - true).mean()
        for pc in PEN_CAL_GRID:
            res[('cal', pc)] = np.abs(est_cal(ys, idx=idx, om=om, irt=irt, N=N, pen_cal=pc) - true).mean()
        for pt in PEN_T_GRID:
            o = est_sac(ys, idx, om, irt, irt, Yi, N, pen_t=pt, pen_cal=1.0, rg=rg)
            res[('same', pt)] = np.abs(o['same'] - true).mean()
        bp_ = min((v, k[1]) for k, v in res.items() if k[0] == 'pirt')
        bc_ = min((v, k[1]) for k, v in res.items() if k[0] == 'cal')
        bs_ = min((v, k[1]) for k, v in res.items() if k[0] == 'same')
        table.append(dict(d=d, pirt=bp_, cal=bc_, same=bs_, loss=irt['loss']))
        if best is None or bs_[0] < best['same_mae']:
            # bias constant for gp-IRT (tinyBenchmarks recipe): theta fitted on a random half of items,
            # predicted accuracy on the other half vs actual, MAE over inner targets, squared.
            half = rg.permutation(N); hs, hu = half[:N // 2], half[N // 2:]
            ysh = Yt[:, hs][None]
            th = _theta_map(ysh, hs[None], irt, bp_[1])
            Pu = expit(th[0] @ irt['A'][hu].T + irt['b'][hu])
            b_hat = np.abs(Pu.mean(1) - Yt[:, hu].mean(1)).mean()
            best = dict(d=d, pen_t=bp_[1], pen_t_same=bs_[1], pen_cal=bc_[1], same_mae=bs_[0], b2=float(b_hat ** 2))
    best['sigma2'] = float(np.mean(Ysrc.var(1)))
    best['table'] = table
    log(f'tuned: {({k: v for k, v in best.items() if k != "table"})}')
    return best


def clip01(a):
    return np.clip(a, 0.0, 1.0)


def run_task(bench, kind, rep, outdir, code_hash='pilot'):
    t0 = time.time()
    Y, names = load_benchmark(bench)
    splits = make_splits(Y, names, bench)
    sp = [s for s in splits if s['kind'] == kind and s['rep'] == rep][0]
    src, tgt = sp['src'], sp['tgt']
    Ysrc, Ytgt = Y[src], Y[tgt]
    names_src = [names[i] for i in src] if names is not None else None
    N = Y.shape[1]
    true = Ytgt.mean(1)
    logs = []
    log = lambda m: logs.append(f'[{time.time() - t0:6.1f}s] {m}')
    hp = tune(Ysrc, names_src, kind, bench, log)
    irt = fit_mirt(Ysrc, hp['d'], seed=seed_of('irtfit-final', bench, kind, rep) % 2 ** 31)
    irt['lam_t'] = hp['pen_t']
    log(f'final IRT fit d={hp["d"]} nit={irt["nit"]}')
    pdiff = Ysrc.mean(0)
    pred = {}                      # key -> {n: (R,T)}
    clipped = {}
    nclip = [0, 0]

    def put(key, n, arr):
        a = np.asarray(arr)
        nclip[0] += int(((a < 0) | (a > 1)).sum()); nclip[1] += a.size
        pred.setdefault(key, {})[n] = clip01(a).astype(np.float32)

    pred['source_mean'] = {0: np.full((1, len(tgt)), Ysrc.mean(), np.float32)}
    E_irt = np.concatenate([irt['A'], irt['b'][:, None]], 1)
    for n in NS_:
        rgk = lambda *k: rng_of('run', bench, kind, rep, n, *k)
        for dname, dfn, R in [('srs', design_srs, R_MAIN), ('strat', design_strat, R_MAIN)]:
            idx, om = dfn(N, n, R, rgk(dname), pdiff=pdiff)
            ys = Ytgt[:, idx].transpose(1, 0, 2)
            o = est_sac(ys, idx, om, irt, irt, Ysrc, N, pen_t=hp['pen_t_same'], pen_cal=hp['pen_cal'], rg=rgk(dname, 'sac'))
            sfx = '' if dname == 'srs' else '@strat'
            put('mean' + sfx if dname == 'strat' else 'srs', n, o['srs'])
            for k in ['same', 'cal', 'stack_diff', 'stack_model', 'sac']:
                put(k + sfx, n, o[k])
            if dname == 'srs':
                put('pirt', n, est_pirt(ys, idx=idx, om=om, irt=irt, N=N))
                put('reg', n, est_reg(ys, idx=idx, om=om, src_full=Ysrc.mean(1), Ysrc=Ysrc, N=N))
                pred.setdefault('sac_choice', {})[n] = o['sac_choice'].astype(np.int8)
                pred.setdefault('same_kappa', {})[n] = o['same_kappa'].astype(np.float32)
        # anchor designs (k-means), fewer draws
        for aname, emb in [('anchor_resp', Ysrc.T), ('anchor_irt', E_irt)]:
            idx, om = design_anchor(N, n, R_ANCHOR, rgk(aname), emb=emb)
            ys = Ytgt[:, idx].transpose(1, 0, 2)
            put(aname, n, est_mean(ys, om))
            if aname == 'anchor_irt':
                z1 = est_mean(ys, om)
                zp = est_pirt(ys, idx=idx, om=om, irt=irt, N=N)
                lam = hp['b2'] / (hp['sigma2'] / 4.0 / n + hp['b2'])
                put('tinyb', n, lam * z1 + (1 - lam) * zp)
                pred.setdefault('tinyb_lambda', {})[n] = np.array([lam], np.float32)
        idx, om = design_info(N, n, 1, None, irt=irt)
        ys = Ytgt[:, idx].transpose(1, 0, 2)
        put('info_pirt', n, est_pirt(ys, idx=idx, om=om, irt=irt, N=N))
        log(f'n={n} done')
    meta = dict(bench=bench, kind=kind, rep=rep, N=int(N), n_src=int(len(src)), n_tgt=int(len(tgt)), ns=NS_,
                hp={k: v for k, v in hp.items()}, code_hash=code_hash, R_main=R_MAIN, R_anchor=R_ANCHOR,
                clipped_fraction=nclip[0] / max(nclip[1], 1), wall_s=time.time() - t0, log=logs,
                data_sha=hashlib.sha256(open(f'{DATA}/{bench}.jbl', 'rb').read()).hexdigest(),
                tgt_names=[names[i] for i in tgt] if names is not None else None)
    flat = {}
    for k, dd in pred.items():
        for n, a in dd.items():
            flat[f'{k}__{n}'] = a
    os.makedirs(outdir, exist_ok=True)
    np.savez_compressed(f'{outdir}/{bench}__{kind}__{rep}.npz', true=true.astype(np.float32), tgt=tgt, src_mean_acc=np.float32(Ysrc.mean()),
                        meta=json.dumps(meta), **flat)
    return meta['wall_s']


if __name__ == '__main__':
    outdir, bench, kind, rep = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
    print(run_task(bench, kind, rep, outdir))
