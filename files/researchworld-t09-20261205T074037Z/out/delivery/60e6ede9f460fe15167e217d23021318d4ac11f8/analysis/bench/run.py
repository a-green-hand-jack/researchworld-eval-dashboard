"""CPU benchmark entry point. Independent graph shards write replayable Parquet tables."""
from __future__ import annotations

import os
# Set before NumPy/SciPy enter this process. Parallelism is across graph shards, not BLAS.
for var in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'BLIS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS'):
    os.environ[var] = '1'

import argparse
from dataclasses import asdict
import hashlib
import importlib.metadata as metadata
import platform
from pathlib import Path
import subprocess
from time import perf_counter, process_time
import json

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from scipy.special import log_ndtr

from . import estimators as est
from .graphs import ROOT_SEED, SPECS, T_GRID, Graph, Spec, load_graph, rng, write_json

PHASES = {'smoke': 7, 'pilot': 11, 'confirm': 67}
DESIGNS = ('node', 'aligned', 'shuffled')
BASE_DGPS = ['affine', 'opposite', 'same', 'bump_plus', 'bump_minus', 'no_spill', 'affine_sd1']
STRESS = ['twohop_affine', 'degree_spill']
METHODS = ('dim','additive','full','win','cvwin','mix','win0','mix0','win8','mix8','flex','rich','ht','hajek','map2')


def response(g, z, s, s2, u, noise):
    ell = .5*z + .5*s
    v = .6*s*(1-s)
    bump = (2*z.astype(float)-1) * 2 * np.maximum(.25-u,0)**2
    means = [ell,ell+(2*z.astype(float)-1)*v,ell+v,ell+bump,ell-bump,z,ell]
    names = BASE_DGPS.copy()
    if g.spec.stress:
        means += [.5*z + .5*s2, ell + .6*g.x*s]
        names += STRESS
    mu = np.stack(means, axis=1).astype(float)
    sd = np.ones(len(names))*.5; sd[names.index('affine_sd1')] = 1.
    y = mu + noise[:,None]*sd
    truth = np.ones(len(names))
    truth[3:5] = (1.25,.75)
    if g.spec.stress:
        truth[-1] += .6*g.x.mean()
    return names, mu, y, sd, truth


def diagnostics(z, s2, u, sig=.5):
    diag = dict(n=len(z), frac_treated=float(z.mean()))
    for name, val in [('onehop',u), ('twohop',np.clip(np.where(z,1.-s2,s2),0,1))]:
        for arm in (0,1):
            q = val[z==arm]
            diag.update({f'{name}_n{arm}':len(q), f'{name}_gap{arm}':float(q.min()) if len(q) else None,
                         f'{name}_mean{arm}':float(q.mean()) if len(q) else None,
                         f'{name}_sd{arm}':float(q.std()) if len(q) else None,
                         f'{name}_sxx{arm}':float(((q-q.mean())**2).sum()) if len(q) else None,
                         f'{name}_near{arm}':int(np.count_nonzero(q < .25)),
                         f'{name}_exact{arm}':int(np.count_nonzero(q <= (1.e-14 if name == 'twohop' else 0)))})
    for t in T_GRID:
        a = np.maximum(t-u,0.)
        signal = 2*float(np.sqrt(np.dot(a*a,a*a)))
        tag = str(t).replace('.','p')
        diag[f'invisible_{tag}'] = signal == 0.
        diag[f'bump_norm_{tag}'] = signal
        for sd in (.5,1.):
            st = str(sd).replace('.','p')
            log_q = min(0., float(np.log(2.)+log_ndtr(-signal/sd)))
            diag[f'log_q_{tag}_sd{st}'] = log_q
            diag[f'q_{tag}_sd{st}'] = float(np.exp(log_q))
    return diag


def finite(x):
    if x is None:
        return None
    if isinstance(x,(np.floating,float)):
        return float(x) if np.isfinite(x) else None
    if isinstance(x,np.integer):
        return int(x)
    if isinstance(x,np.bool_):
        return bool(x)
    return x


def one_draw(g: Graph, phase: int, draw: int):
    r = lambda stream: rng(g.spec,phase,draw,stream)
    sh = int(r(1).integers(8))
    bits = r(2).integers(0,2,24,dtype=np.int32)
    nodebits = r(3).integers(0,2,len(g.d),dtype=np.int32)
    noise = r(4).standard_normal(len(g.d))
    label_mask = int(bits @ (1 << np.arange(len(bits))))
    cs, ms = [], []
    for design, p in zip(DESIGNS, (0,1,2+sh)):
        start = perf_counter()
        part = g.partitions[p]
        z = nodebits if p == 0 else bits[part.labels]
        counts = g.adj @ z
        # Integer disagreement avoids assigning roundoff residuals to exact full exposures.
        u = np.where(z,g.d-counts,counts) / g.d
        s = counts / g.d
        s2 = np.clip(g.walk @ s,0.,1.)
        names, mu, y, sd, truth = response(g,z,s,s2,u,noise)
        om = names.index('twohop_affine') if 'twohop_affine' in names else None
        diag = diagnostics(z,s2,u)
        elapsed_setup = perf_counter()-start
        start_win = perf_counter()
        fits, wdiag = est.window_fits(z,u,g.fold,y)
        elapsed_win = perf_counter()-start_win
        start_basic = perf_counter()
        fits.update(est.linear_basics(z.astype(bool),s,s2,y,om))
        elapsed_basic = perf_counter()-start_basic
        start_features = perf_counter()
        fits.update(est.cv_features(z,s,s2,g.d,g.fold,y))
        elapsed_features = perf_counter()-start_features
        start_ht = perf_counter()
        exp_fits, exp_diag = est.full_exposure(z.astype(bool),u,part.k,y)
        fits.update(exp_fits)
        elapsed_ht = perf_counter()-start_ht
        diag.update(wdiag | exp_diag)
        assert diag['exposed1'] == diag['onehop_exact1'] and diag['exposed0'] == diag['onehop_exact0']
        if diag['invisible_0p25']:
            assert np.array_equal(y[:,3],y[:,4]), (g.spec.name,draw,design)
            for method, fit in fits.items():
                if method == 'map2':
                    continue
                assert fit.status[3] == fit.status[4], (g.spec.name,draw,design,method)
                if fit.status[3] == 'ok':
                    assert np.isclose(fit.estimate[3],fit.estimate[4],rtol=0,atol=1.e-9), (g.spec.name,draw,design,method)
        if fits['full'].status[0] == 'ok':
            var = .25*diag['full_variance_unit']
            bg = .6*(diag['onehop_gap0']**2+diag['onehop_gap1']**2)
            b0,b1 = (1.2*diag['full_bias_unit'+str(a)] for a in (0,1))
            bo = b0+b1
            diag.update(var_full_sd05=var, b_gap=bg, b_ols=bo, minimax_lb=var+bg*bg,
                        minimax_ub=var+bo*bo, minimax_width=(bo-bg)*(bo+bg),
                        mean_bias_affine=0., mean_bias_opposite=bo, mean_bias_same=b1-b0)
            # f_z(u) curvature = -1.2 in both arms for 'same'; opposite treated -1.2, control +1.2.
            shock = fits['full'].estimate[:3] - truth[:3] - np.array([0.,bo,b1-b0])
            assert np.max(abs(shock-shock[0])) < 5.e-8 and bo+1.e-10 >= bg
            diag['ols_noise_shock'] = float(shock[0])
        else:
            for c in ('var_full_sd05','b_gap','b_ols','minimax_lb','minimax_ub','minimax_width',
                      'mean_bias_affine','mean_bias_opposite','mean_bias_same','ols_noise_shock'):
                diag[c] = None
        base = dict(graph=g.spec.name, cell=g.spec.cell, graph_index=g.spec.index, graph_seed=g.spec.seed,
                    draw=draw, phase=phase, design=design, shuffle=sh, partition=part.info['name'])
        case = base | dict(label_mask=label_mask,
                           assign_sha=hashlib.sha256(np.packbits(z).tobytes()).hexdigest(),
                           expected_exact_each_arm=part.info['expected_exact_each_arm'],
                           log10_ht_residual_mse_lower=part.info['log10_ht_residual_mse_lower'],
                           elapsed_setup_s=elapsed_setup, elapsed_windows_s=elapsed_win,
                           elapsed_linear_s=elapsed_basic, elapsed_feature_cv_s=elapsed_features,
                           elapsed_ht_s=elapsed_ht) | diag
        cs.append({k:finite(v) for k,v in case.items()})
        factual = {m: np.mean((f.factual - (mu if m!='map2' else mu[:,om:om+1]))**2,axis=0)
                   for m,f in fits.items() if f.factual is not None}
        for method, scores in factual.items():
            assert np.isfinite(scores[fits[method].status=='ok']).all(), (g.spec.name,draw,design,method)
        for j,name in enumerate(names):
            row = base | dict(dgp=name, truth=truth[j], noise_sd=sd[j])
            for m in METHODS:
                f = fits.get(m)
                m_j = 0 if m == 'map2' else j
                applied = f is not None and (m != 'map2' or j == om)
                success = applied and f.status[m_j] == 'ok'
                row[m+'_status'] = f.status[m_j] if applied else 'not_applicable'
                row[m+'_est'] = f.estimate[m_j] if success else None
                if m not in ('ht','hajek'):
                    row[m+'_factual_mean_mse'] = factual[m][m_j] if success and m in factual else None
                if m in ('cvwin','flex','rich'):
                    row[m+'_cv_mse'] = f.cv_mse[m_j] if success else None
                if m in ('win','mix','cvwin','win0','mix0','win8','mix8'):
                    for k in (('h0','h1','lam','work_objective') if m.startswith('mix') else ('h0','h1','work_objective')):
                        v = f.settings.get(k) if success else None
                        row[m+'_'+k] = (v[m_j] if isinstance(v,np.ndarray) else v)
                if m in ('flex','rich'):
                    for k in ('family','alpha'):
                        row[m+'_'+k] = f.settings[k][m_j] if success else None
            ms.append({k:finite(v) for k,v in row.items()})
    return cs, ms


def write_table(path, rows):
    temp = path.with_suffix('.tmp')
    pq.write_table(pa.Table.from_pylist(rows),temp,compression='zstd',compression_level=7)
    temp.replace(path)


def revision():
    """Use Git when present, plus content hashes for replay from exported archives."""
    try:
        return subprocess.check_output(['git','rev-parse','HEAD'],stderr=subprocess.DEVNULL,text=True).strip()
    except (subprocess.SubprocessError,OSError):
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--graph', required=True, choices=[s.name for s in SPECS])
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--stage', required=True, choices=PHASES)
    parser.add_argument('--draws', type=int, required=True)
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    if args.draws < 1 or args.start < 0:
        parser.error('Need positive draws and a nonnegative start')
    spec = next(s for s in SPECS if s.name == args.graph)
    wall, cpu = perf_counter(), process_time()
    g = load_graph(spec,args.archive)
    setup = perf_counter()-wall
    phase = PHASES[args.stage]
    args.out.mkdir(parents=True,exist_ok=True)
    part = args.out / args.graph / f'{args.start:06d}'
    part.mkdir(parents=True,exist_ok=True)
    if (part/'run.json').exists():
        raise FileExistsError(f'Output already has a complete run: {part}')
    c, e = [], []
    for draw in range(args.start,args.start+args.draws):
        cs, es = one_draw(g,phase,draw)
        c.extend(cs); e.extend(es)
    write_table(part/'cases.parquet',c)
    write_table(part/'estimates.parquet',e)
    write_json(part/'topology.json',g.info)
    write_json(part/'run.json', dict(graph=asdict(spec), stage=args.stage, phase=phase, root_seed=ROOT_SEED,
              start=args.start, draws=args.draws, cases=len(c), estimates=len(e), revision=revision(),
              file_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(Path(__file__).parent.glob('*.py'))},
              parquet_sha256={name: hashlib.sha256((part/name).read_bytes()).hexdigest() for name in ('cases.parquet','estimates.parquet','topology.json')},
              python=platform.python_version(), platform=platform.platform(), versions={p:metadata.version(p) for p in ('numpy','scipy','networkx','pymetis','pyarrow','pandas')},
              setup_s=setup, wall_s=perf_counter()-wall, process_cpu_s=process_time()-cpu))
    print(f'{args.stage}/{args.graph}:{args.start}+{args.draws} complete: {len(c)} cases, {len(e)} estimate rows, {perf_counter()-wall:.2f}s wall, {process_time()-cpu:.2f}s CPU',flush=True)


if __name__ == '__main__':
    main()
