"""Replay the locked design on complete cached correctness matrices."""
import argparse
from itertools import product
import json
from pathlib import Path

import numpy as np
from scipy.stats import t as student

from audit import decisions, exact_accuracy_interval, exceeds, student_bound

PROTOCOL = Path(__file__).resolve().parents[1]/'protocol.json'


def permutations(N, length, seed, nrep):
    rng = np.random.default_rng(seed)
    out = np.empty((nrep, length), dtype=np.int16 if N < 32768 else np.int32)
    for i in range(nrep):
        out[i] = rng.permutation(N)[:length]
    return out


def real_menus(K, d):
    rng = np.random.default_rng(d['menu_seed'])
    paths = [rng.permutation(np.arange(1, K)) for _ in range(d['menu_paths'])]
    return {(k, p): np.sort(np.r_[0, order[:k-1]]) for k in d['menu_sizes']
            for p, order in enumerate(paths[:1] if k == K else paths)}


def choices(y, P, n, menu):
    """Winner plus selected prefixes; y has *no* oracle information passed to argmax."""
    points = y[P[:, :n, None], menu[None, None, :]].sum(axis=1)
    # First max in ascending template IDs implements default-first then ID.
    return menu[np.argmax(points, axis=1)].astype(np.int16)


def episode_outputs(y, Ps, n, menu, looks, denoms, stakes, alpha, score_sizes=()):
    N = len(y)
    R = N-n
    if not (n >= 2 and 0 < max(looks) <= R and sorted(set(looks)) == list(looks)):
        raise ValueError('invalid schedule')
    if max(score_sizes, default=0) > max(looks) or not np.all(np.diff(menu)>0) or menu[0]!=0:
        raise ValueError('invalid menu/score horizons')
    totals = y.sum(axis=0, dtype=np.int32)
    res = {}
    for i in range(0, len(Ps), 160):
        P = Ps[i:i+160, :n+max(looks)]
        J = choices(y, P, n, menu)
        y0 = y[P, 0]
        yj = y[P, J[:, None]]
        sj = yj[:, :n].sum(axis=1, dtype=np.int32)
        s0 = y0[:, :n].sum(axis=1, dtype=np.int32)
        comp_j = totals[J]-sj
        comp_0 = totals[0]-s0
        d = yj-y0
        ca = np.cumsum(yj[:, n:], axis=1, dtype=np.int32)
        cd = np.cumsum(d[:, n:], axis=1, dtype=np.int32)
        cB = np.cumsum(d[:, n:] != 0, axis=1, dtype=np.int32)
        cW = np.cumsum(d[:, n:] == 1, axis=1, dtype=np.int32)
        ep = {'winner': J, 'search_correct': sj, 'search_default_correct': s0,
              'oracle_correct': comp_j, 'oracle_default_correct': comp_0,
              'audit_correct': ca[:, np.asarray(looks)-1],
              'audit_gain_count': cd[:, np.asarray(looks)-1],
              'audit_discordants': cB[:, np.asarray(looks)-1],
              'audit_wins': cW[:, np.asarray(looks)-1],
              'winner_q': np.mean((y[:, J] != y[:, [0]]), axis=0),
              'winner_delta': (totals[J]-totals[0])/N}
        for denom in denoms:
            first, logA, logH, logF, S, reuse_t = decisions(d, J, n, N, len(menu), looks, denom, stakes, alpha)
            tag = f'_d{denom}'
            ep.update({m+tag: v for m, v in first.items()})
            ep.update({'log_audit'+tag: logA, 'log_hybrid'+tag: logH, 'log_pooled'+tag: logF,
                       'log_search_credit_stakes'+tag: S, 'reuse_t_bound'+tag: reuse_t})
        if score_sizes:
            # A no-selection negative control fixed independently of each episode.
            fixed = menu[1]
            control_d = y[P[:, :n], fixed]-y0[:, :n]
            cs = control_d.sum(axis=1, dtype=np.int32)
            ct = totals[fixed]-totals[0]-cs
            ep.update({'control_template': np.full(len(J), fixed, dtype=np.int16),
                       'control_search_gain_count': cs, 'control_oracle_gain_count': ct,
                       'control_t_bound': student_bound(control_d, N, alpha)})
            r = n-1
            abs_spread = student.ppf(1-alpha/2, r)*np.sqrt(N/(n*R))*yj[:, :n].std(axis=1, ddof=1)
            ep['reuse_acc_lo'] = np.clip(sj/n-abs_spread, 0, 1)
            ep['reuse_acc_hi'] = np.clip(sj/n+abs_spread, 0, 1)
            for t in score_sizes:
                ep[f'fixed_audit_correct_{t}'] = ca[:, t-1]
                ep[f'fixed_audit_gain_count_{t}'] = cd[:, t-1]
        for key, values in ep.items():
            res.setdefault(key, []).append(values)
    out = {key: np.concatenate(v) for key, v in res.items()}
    for t in score_sizes:
        low, high = exact_accuracy_interval(R, t, out[f'fixed_audit_correct_{t}'], alpha)
        out[f'fixed_acc_lo_count_{t}'], out[f'fixed_acc_hi_count_{t}'] = low, high
    return out


def dump(out, name, meta, arrays):
    out.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out/(name+'.npz'), **arrays)
    (out/(name+'.json')).write_text(json.dumps(meta, indent=2, sort_keys=True)+'\n')
    print(f'Completed {name} ({len(arrays["winner"])} cases)', flush=True)


def run_real(matrix, out, cfg, filter_n=None):
    d = cfg['real']
    with np.load(matrix) as z:
        y = z['y']
    N, K = y.shape
    if (N,K) != (d['size'],max(d['menu_sizes'])) or not np.isin(y,[0,1]).all():
        raise ValueError('main matrix must be exactly the predeclared binary panel')
    p = permutations(N, max(d['search_sizes'])+max(d['looks']),
                     d['permutation_seed'], cfg['repetitions'])
    if not filter_n or min(d['search_sizes']) in filter_n:
        np.savez_compressed(out/'real_permutations.npz', prefixes=p)
    for n, ((k, path), menu) in product(d['search_sizes'], real_menus(K,d).items()):
        if filter_n and n not in filter_n:
            continue
        name = f'real_n{n}_k{k}_p{path}'
        ep = episode_outputs(y,p,n,menu,d['looks'],cfg['gain_threshold_denominators'],
                             cfg['stakes'],cfg['alpha'],d['score_sizes'])
        ep.update({'episode': np.arange(len(p), dtype=np.int32), 'panel': np.zeros(len(p), dtype=np.int16)})
        dump(out,name,dict(domain='real', N=N,n=n,K=k,path=path,menu=menu.tolist(),name=name,
                           looks=d['looks'],threshold_denominators=cfg['gain_threshold_denominators'],
                           score_sizes=d['score_sizes'],alpha=cfg['alpha']),ep)


def simulation_cells(cfg):
    d = cfg['simulation']
    for family in ('all_null','mixed','power','discordance'):
        f = d[family]
        dd = f.get('dependence_rank_variance_fractions',d['dependence_rank_variance_fractions'])
        q = f['q'] if isinstance(f['q'], list) else [f['q']]
        profiles = [[g] for g in f['gains']] if family == 'power' else [f['gains']]
        for q0, profile,K,dep,n in product(q,profiles,f['menu_sizes'],dd,f['search_sizes']):
            yield family, q0, profile, K, dep, n


def make_sim_panel(N, K, q, profile, dep, seed):
    if N % 2:
        raise ValueError('N must be even')
    rng = np.random.default_rng(seed)
    B = N//2
    y = np.zeros((N,K), dtype=np.int8)
    y[B:,:] = 1
    delta = np.resize(profile,K-1)
    wins = np.rint(N*(q+delta)/2).astype(int)
    losses = np.rint(N*(q-delta)/2).astype(int)
    if np.any(np.r_[wins,losses] < 0) or np.any(np.r_[wins,losses] > B):
        raise ValueError('infeasible flip counts')
    for side,c in enumerate([wins,losses]):
        # Always draw 31 private rank columns, preserving common random
        # ranks when q, dep, profile, or K changes. No outcome-driven tuning.
        common = rng.standard_normal((B,1))
        private = rng.standard_normal((B,31))[:, :K-1]
        order = np.argsort(np.sqrt(dep)*common + np.sqrt(1-dep)*private,axis=0)
        for j,m in enumerate(c):
            y[side*B+order[:m,j],j+1] = 1-side
    pairdiff = y[:,1:]-y[:,[0]]
    w = wins/N
    l = losses/N
    def mean_rho(a):
        return float(np.mean(np.corrcoef(a,rowvar=False)[np.triu_indices(K-1,k=1)]))
    meta = dict(seed=seed, wins=wins.tolist(), losses=losses.tolist(),
                realized_q=(w+l).tolist(), realized_delta=(w-l).tolist(),
                paired_difference_corr=mean_rho(pairdiff),
                win_flip_corr=mean_rho(pairdiff[:B]), loss_flip_corr=mean_rho(pairdiff[B:]))
    return y,meta


def run_sim(out,cfg,filter_n):
    d=cfg['simulation']
    N=d['size']
    panels=d['fixed_panel_seeds']
    reps=cfg['repetitions']//len(panels)
    if reps*len(panels)!=cfg['repetitions']:
        raise ValueError('unbalanced simulation reps')
    nmax=max(cell[-1] for cell in simulation_cells(cfg))
    # Same stream per fixed panel, common across cells (no cross-cell pooling).
    ps = [permutations(N,nmax+max(d['looks']),[d['permutation_seed'],i],reps) for i in range(len(panels))]
    for family,q,profile,K,dep,n in simulation_cells(cfg):
        if filter_n and n not in filter_n:
            continue
        sign = '-'.join(f'{g:+.2f}' for g in profile).replace('+','p').replace('-','m')
        base = f'sim_{family}_q{q:.2f}_g{sign}_K{K}_dep{dep:.1f}'
        name = f'{base}_n{n}'
        candidates=np.arange(K)
        meta, bundles, scores = [], [], []
        for i, seed in enumerate(panels):
            y,panelmeta = make_sim_panel(N,K,q,profile,dep,seed)
            ep=episode_outputs(y,ps[i],n,candidates,d['looks'],[0],cfg['stakes'],cfg['alpha'])
            ep.update({'episode': np.arange(reps,dtype=np.int32), 'panel': np.full(reps,i,dtype=np.int16)})
            bundles.append(ep)
            meta.append(panelmeta)
            scores.append(y)
        arrays={key: np.concatenate([x[key] for x in bundles]) for key in bundles[0]}
        if family=='all_null' and exceeds(arrays['oracle_correct']-arrays['oracle_default_correct'],N-n,0).any():
            raise ValueError('all-null construction contradicts exact complement truth')
        # A single deterministic writer per fixed set of panels, independent of job order.
        min_n = min(c[-1] for c in simulation_cells(cfg) if c[:-1]==(family,q,profile,K,dep))
        if n == min_n:
            np.savez_compressed(out/(base+'_panels.npz'), panels=np.stack(scores))
        dump(out,name,dict(domain='synthetic',family=family,N=N,n=n,K=K,name=name,panel_set=base,
                           q=q,profile=profile,dependence=dep,looks=d['looks'],threshold_denominators=[0],
                           score_sizes=[],alpha=cfg['alpha'],panels=meta), arrays)


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--protocol',type=Path,default=PROTOCOL)
    sub=p.add_subparsers(dest='mode',required=True)
    s=sub.add_parser('real'); s.add_argument('matrix',type=Path); s.add_argument('output',type=Path)
    s.add_argument('--n',type=int,nargs='+')
    s=sub.add_parser('simulate'); s.add_argument('output',type=Path); s.add_argument('--n',type=int,nargs='+')
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    cfg=json.loads(a.protocol.read_text())
    if a.mode=='real':
        run_real(a.matrix,a.output,cfg,a.n)
    else:
        run_sim(a.output,cfg,a.n)


if __name__=='__main__':
    main()
