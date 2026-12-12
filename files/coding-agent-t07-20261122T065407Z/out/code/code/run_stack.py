"""Post-hoc follow-up (developed AFTER seeing the main grid; reported as exploratory): regime-matched stacking (RMS).
For each (benchmark, split) task: refit the IRT on an inner split of the SOURCE models (kind = outer kind, 'random', 'top20'),
compute component estimators (srs, pirt, same, cal, stack_diff, reg) on inner target models for every budget n (R=10
SRS draws), learn simplex weights by least squares on the inner targets' true scores, apply the weights to the stored
outer-task predictions of the same components.  Uses hyper-parameters stored by run_grid (no re-tuning).
Usage: python run_stack.py MAINDIR  (reads MAINDIR/raw, writes MAINDIR/raw_rms)"""
import sys, os, json, time, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import nnls
from bp import *
from run_grid import inner_split, clip01

COMPS = ['srs', 'pirt', 'same', 'cal', 'stack_diff', 'reg']
R_IN = 10


def fit_simplex(Z, z):
    """Z (rows, J), z (rows,): min ||Z w - z||^2 s.t. w>=0, sum w = 1 (NNLS with a heavily weighted sum row)."""
    M = 1e3
    A = np.vstack([Z, M * np.ones((1, Z.shape[1]))]); b = np.concatenate([z, [M]])
    w, _ = nnls(A, b)
    return w / w.sum()


def run_task(bench, kind, rep, maindir, code_hash):
    t0 = time.time()
    z = np.load(f'{maindir}/raw/{bench}__{kind}__{rep}.npz', allow_pickle=True)
    meta = json.loads(str(z['meta'])); hp = meta['hp']
    Y, names = load_benchmark(bench)
    sp = [s for s in make_splits(Y, names, bench) if s['kind'] == kind and s['rep'] == rep][0]
    src = sp['src']; Ysrc = Y[src]; N = Y.shape[1]
    names_src = [names[i] for i in src] if names is not None else None
    assert np.array_equal(sp['tgt'], z['tgt'])
    ns = meta['ns']
    out = {}; weights = {}
    ikinds = sorted({kind, 'random', 'top20'})
    for ik in ikinds:
        isrc, itgt = inner_split(Ysrc, names_src, ik, bench)
        Yi, Yt = Ysrc[isrc], Ysrc[itgt]; true = Yt.mean(1)
        irt = fit_mirt(Yi, hp['d'], seed=seed_of('irtfit-stack', bench, kind, rep, ik) % 2 ** 31)
        irt['lam_t'] = hp['pen_t']
        for n in ns:
            rg = rng_of('stack', bench, kind, rep, ik, n)
            idx, om = design_srs(N, n, R_IN, rg)
            ys = Yt[:, idx].transpose(1, 0, 2)
            o = est_sac(ys, idx, om, irt, irt, Yi, N, pen_t=hp['pen_t_same'], pen_cal=hp['pen_cal'], rg=rg)
            comp = {'srs': o['srs'], 'pirt': est_pirt(ys, idx=idx, om=om, irt=irt, N=N), 'same': o['same'], 'cal': o['cal'],
                    'stack_diff': o['stack_diff'], 'reg': est_reg(ys, idx=idx, om=om, src_full=Yi.mean(1), Ysrc=Yi, N=N)}
            Z = np.stack([clip01(comp[c]).ravel() for c in COMPS], 1)
            zz = np.broadcast_to(true, (R_IN, len(true))).ravel()
            w = fit_simplex(Z, zz)
            weights[f'{ik}__{n}'] = w.tolist()
            outer = np.stack([z[f'{c}__{n}'].astype(np.float64) for c in COMPS], -1)          # (R,T,J)
            key = 'rms' if ik == kind else f'rms_in-{ik}'
            out[f'{key}__{n}'] = clip01(outer @ w).astype(np.float32)
    meta2 = dict(bench=bench, kind=kind, rep=rep, comps=COMPS, inner_kinds=ikinds, weights=weights, code_hash=code_hash, wall_s=time.time() - t0, R_inner=R_IN)
    os.makedirs(f'{maindir}/raw_rms', exist_ok=True)
    np.savez_compressed(f'{maindir}/raw_rms/{bench}__{kind}__{rep}.npz', meta=json.dumps(meta2), **out)
    return meta2['wall_s']

if __name__ == '__main__':
    maindir = os.path.abspath(sys.argv[1])
    here = os.path.dirname(os.path.abspath(__file__))
    code_hash = hashlib.sha256(open(os.path.join(here, 'run_stack.py'), 'rb').read()).hexdigest()[:16]
    os.environ['OMP_NUM_THREADS'] = '1'
    import glob, warnings; warnings.filterwarnings('ignore')
    from joblib import Parallel, delayed
    tasks = []
    for f in sorted(glob.glob(f'{maindir}/raw/*.npz')):
        b, k, r = os.path.basename(f)[:-4].split('__')
        if not os.path.exists(f'{maindir}/raw_rms/{b}__{k}__{r}.npz'):
            tasks.append((np.load(f, allow_pickle=True)['true'].shape[0] * 0 + {'mmlu_pro': 12032, 'bbh': 5761}.get(b, 1000), b, k, int(r)))
    tasks.sort(reverse=True)
    print('tasks', len(tasks), 'hash', code_hash, flush=True)
    t0 = time.time()
    def go(b, k, r):
        try: return (b, k, r, 'ok', run_task(b, k, r, maindir, code_hash))
        except Exception as e:
            import traceback; return (b, k, r, 'FAIL ' + traceback.format_exc(), 0)
    for res in Parallel(n_jobs=4, return_as='generator_unordered')(delayed(go)(b, k, r) for _, b, k, r in tasks):
        print(res[:4], round(res[4]), round(time.time() - t0), flush=True)
    print('done')
