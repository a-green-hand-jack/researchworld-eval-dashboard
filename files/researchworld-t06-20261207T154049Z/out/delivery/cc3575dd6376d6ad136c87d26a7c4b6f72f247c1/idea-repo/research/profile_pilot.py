"""Idea-development smoke test, not the paper's analysis. Run single-threaded.

Uses only fixture labels and predeclared developmental rotations/season.
"""
import hashlib
import itertools
import json
import math
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.linalg import null_space, solve
from scipy.optimize import minimize
from scipy.special import expit


def dev(key):
    digest = hashlib.sha256(f"leaderboard-pilot-v1:{key}".encode()).digest()
    return int.from_bytes(digest[:4], "big") % 5 == 0


def canon(a, b, y):
    return (a, b, y) if a < b else (b, a, 1-y)


def make_board(rows):
    labels = sorted({a for a, b, y in rows} | {b for a, b, y in rows})
    pos = {a: i for i, a in enumerate(labels)}
    pairs = sorted({(a, b) for a, b, _ in rows})
    lookup = {e: i for i, e in enumerate(pairs)}
    X = np.zeros((len(pairs), len(labels)))
    for (a, b), x in zip(pairs, X, strict=True):
        x[pos[a]], x[pos[b]] = 1, -1
    ii = np.array([lookup[a, b] for a, b, _ in rows])
    yy = np.array([y for _, _, y in rows])
    n = np.bincount(ii, minlength=len(X))
    W = np.bincount(ii, weights=yy, minlength=len(X))
    caps = Counter(zip(ii, yy))
    return labels, X, n, W, caps, ii, yy


def fit(X, n, w, Q=None, start=None):
    # Unit ridge in count-scaled likelihood; restricted fit uses an orthonormal basis.
    Q = np.eye(X.shape[1]) if Q is None else Q
    Z = X @ Q
    t = np.zeros(Z.shape[1]) if start is None else Q.T @ start

    def obj(v):
        h = Z @ v
        return float(n @ np.logaddexp(0, h) - w @ h + 0.5 * (v @ v))

    for _ in range(75):
        z = Z @ t
        g = Z.T @ (n * expit(z) - w) + t
        if np.linalg.norm(g) < 5e-8:
            return Q @ t
        curvature = n * expit(z) * expit(-z)
        H = Z.T @ (curvature[:, None] * Z) + np.eye(len(t))
        step = solve(H, g, assume_a='pos')
        if np.linalg.norm(g) < 1e-5:
            t -= step
            continue
        alpha, f = 1., obj(t)
        roundoff = 16 * np.finfo(float).eps * (abs(f) + 1)
        while obj(t - alpha * step) > f - 1e-4 * alpha * (g @ step) + roundoff:
            alpha /= 2
            if alpha < 2 ** -25:
                raise ValueError('line search stalled')
        t -= alpha * step
    raise ValueError('nonconverged pilot fit')


def independent_gap(X, n, w, c):
    def value(t):
        h = X @ t
        return float(n @ np.logaddexp(0, h) - w @ h + 0.5*(t@t)), X.T @ (n*expit(h)-w)+t
    r = minimize(value, np.zeros(X.shape[1]), method='BFGS', jac=True, options={'gtol': 1e-11})
    if np.linalg.norm(value(r.x)[1]) > 2e-7:
        raise ValueError('independent oracle nonconvergence')
    return float(c @ r.x)


def gain(X, n, theta):
    p = X @ theta
    return X.T @ ((n * expit(p) * expit(-p))[:, None] * X) + np.eye(X.shape[1])


def alternatives(y):
    return [1.] if y == 0 else ([0.] if y == 1 else [0., 1.])


def greedy(ids, caps, edge_gain, m):
    edit = np.zeros(len(edge_gain))
    total, spent = 0., 0
    priority = []
    for e, y in ids:
        reward, delta = max((edge_gain[e] * (z-y), z-y) for z in alternatives(y))
        priority.append((reward, e, y, delta))
    for score, e, y, delta in sorted(priority, reverse=True):
        if score <= 0 or spent == m:
            break
        use = min(caps[e, y], m-spent)
        edit[e] += use * delta
        total += use * score
        spent += use
    return total, edit, spent


def prepare_profile(X, n, w, c):
    Q = null_space(c[None, :])
    theta = fit(X, n, w, Q)
    H = gain(X, n, theta)
    h = solve(H, c, assume_a='pos')
    v = h / (c @ h)
    M = Q.T @ H @ Q
    P = X @ Q
    ell = np.sqrt(np.maximum(0, np.einsum('ij,ji->i', P, solve(M, P.T, assume_a='pos'))))
    grad = X.T @ (n*expit(X@theta)-w) + theta
    resid = Q.T @ grad
    b0 = math.sqrt(max(0, resid @ solve(M, resid, assume_a='pos')))
    r_t = Q @ resid
    mp_a0 = (c @ grad)/2 + np.sum(np.abs(r_t - np.mean(r_t)))/2
    assert np.argmax(v) == np.argmax(c) and np.argmin(v) == np.argmin(c)
    return grad @ v, -X @ v, ell, b0, math.sqrt(v @ H @ v), X @ theta, mp_a0


def profile_bound(m, caps, a0, edge_gain, ell, b0, norm_v, z, n):
    S, edit, spent = greedy(caps, caps, edge_gain, m)
    B = b0
    remain = m
    for val, e, y in sorted(((max(abs(z-y) for z in alternatives(y))*ell[e], e, y)
                              for e, y in caps), reverse=True):
        use = min(remain, caps[e, y])
        B += use*val
        remain -= use
    rho = max(ell)
    x = rho * B
    # exp(q)-1-q = x/(1-x)+log(1-x), q=-log(1-x)
    rem = math.inf if x >= 1 else (0 if rho == 0 else max(0, x/(1-x)+math.log1p(-x))/rho)
    crude = float(a0 + S + norm_v*rem)
    if 0 < x < 1:
        width = ell * (-math.log1p(-x)/rho)
        t = np.stack([-width, width, np.clip(-2*z, -width, width)])
        p = expit(z)
        directional = np.maximum(0, np.max(-n*edge_gain * (expit(z+t)-p-p*expit(-z)*t), axis=0)).sum()
        return min(crude, float(a0 + S + directional)), crude, edit, spent
    return crude, crude, edit, spent


def global_bound(m, caps, Xc, mp_a0):
    unit, half = 0, 0
    for (e, y), count in caps.items():
        harm = max(abs(z-y) if (z-y)*Xc[e] <= 0 else 0 for z in alternatives(y))
        unit += count if harm == 1 else 0
        half += count if harm == .5 else 0
    return float(mp_a0 + min(m, unit) + .5*min(max(m-unit, 0), half))


def solve_board(rows, oracle=False):
    begin = time.perf_counter()
    labels, X, n, w, caps, ii, yy = make_board(rows)
    theta = fit(X, n, w)
    order = np.argsort(theta)[::-1]
    H = gain(X, n, theta)
    budgets = sorted({1, *(math.floor(len(rows)*f) for f in [0.001, 0.0025, 0.005, 0.01, 0.02, 0.05])})
    budgets = [0, 1, 2] if oracle else budgets
    summary = {m: Counter() for m in budgets}
    oracle_min_max_error = 0.
    for j in order[1:]:
        c = np.eye(len(theta))[order[0]] - np.eye(len(theta))[j]
        c_clean = -X @ solve(H, c, assume_a='pos')
        a0, g, ell, b0, nv, z, mp_a0 = prepare_profile(X, n, w, c)
        Xc = X @ c
        direct = [ey for ey in caps if abs(Xc[ey[0]]) == 2]
        for m in budgets:
            local_ub, crude_ub, et, kt = profile_bound(m, caps, a0, g, ell, b0, nv, z, n)
            global_ub = global_bound(m,caps,Xc,mp_a0)
            ub = min(local_ub, global_ub)
            _, ec, kc = greedy(caps, caps, c_clean, m)
            direct_imp, ed, kd = greedy(direct, caps, g, m)
            gg = [float(c @ fit(X, n, w+e, start=theta)) for e in [et, ec, ed]]
            record = summary[m]
            record['certified'] += ub < -1e-7
            record['certified_norm_only'] += crude_ub < -1e-7
            record['certified_local'] += local_ub < -1e-7
            record['certified_global'] += global_ub < -1e-7
            record['profile_witness'] += gg[0] < -1e-7
            record['clean_witness'] += gg[1] < -1e-7
            record['direct_witness'] += gg[2] < -1e-7
            record['unresolved'] += ub >= -1e-7 and min(gg) >= -1e-7
            assert max(kt,kc,kd) <= m
            assert not (ub < -1e-7 and min(gg) < -1e-7)
            assert (a0 + direct_imp > 1e-7) == (gg[2] < -1e-7)
            if oracle:
                for k in range(m+1):
                    for ix in itertools.combinations(range(len(ii)), k):
                        for zo in itertools.product(*(alternatives(yy[i]) for i in ix)):
                            delta = np.bincount(ii[list(ix)], weights=np.array(zo)-yy[list(ix)], minlength=len(X))
                            true = independent_gap(X,n,w+delta,c)
                            theta_test = fit(X,n,w+delta,start=theta)
                            oracle_min_max_error = max(oracle_min_max_error, abs(true - c @ theta_test))
                            assert not (ub < -1e-7 and true <= 1e-7), (m, ub, true)
                            record['oracle_reversals'] += true < -1e-7
                            record['oracle_refits'] += 1
    elapsed = time.perf_counter() - begin
    rng = np.random.default_rng(102)
    begin = time.perf_counter()
    noise_count = 0
    m = max(1, len(yy)//100)
    for _ in range(40):
        ix = rng.choice(len(yy), m, replace=False)
        zo = np.where(yy[ix] == .5, rng.integers(0,2,len(ix)), 1-yy[ix])
        delta = np.bincount(ii[ix], weights=zo-yy[ix], minlength=len(X))
        pert = fit(X, n, w+delta, start=theta)
        noise_count += np.max(pert) - pert[order[0]] > 1e-7
    return {'N': int(sum(n)), 'edges': len(n), 'entrants': len(theta), 'tied_rows': int(sum(yy == .5)),
            'runner_up_gap': float(theta[order[0]] - theta[order[1]]), 'budget_diagnostics': summary,
            'certificate_and_witness_seconds': elapsed, 'uniform_40_reversals': int(noise_count),
            'uniform_40_seconds': time.perf_counter()-begin, 'oracle_max_abs_gap_error': oracle_min_max_error}


def mt_panel(root):
    win = {'model_a':1., 'model_b':0., 'tie':.5, 'tie (inconsistent)':.5}
    keys = {}
    for tag in ['human','gpt4']:
        d = pd.read_parquet(root/f'mt-{tag}.parquet')
        d = d[d.question_id.map(dev)]
        votes = {}
        for r in d.itertuples(index=False):
            a,b,y = canon(r.model_a, r.model_b, win[r.winner])
            aa,bb = sorted([(r.model_a, r.conversation_a), (r.model_b, r.conversation_b)], key=lambda x:x[0])
            sig = hashlib.sha256(json.dumps([list(aa[1]),list(bb[1])], sort_keys=True).encode()).hexdigest()
            k = (r.question_id, r.turn, a,b,sig)
            votes.setdefault(k, []).append(y)
        keys[tag] = votes
    both = sorted(keys['human'].keys() & keys['gpt4'].keys())
    assert all(len(keys['gpt4'][k]) == 1 for k in both)
    return [[(k[2],k[3],.5+.5*np.sign(np.sum(keys[tag][k])-.5*len(keys[tag][k])))
             for k in both] for tag in ['human','gpt4']]


def arena_panel(root):
    c = ['id','model_a','model_b','winner_model_a','winner_model_b','winner_tie']
    d = pd.read_csv(root/'arena55k.csv', usecols=c)
    d = d[d.id.map(dev)].dropna(subset=c)
    d = d[(d.model_a != d.model_b) & (d[c[3:]].sum(axis=1)==1)]
    cnt = Counter(d.model_a); cnt.update(d.model_b)
    # 20 records on ~20% pilot matches intended 100 on the full snapshot in workload, not evaluation eligibility.
    rows = [canon(r.model_a,r.model_b,r.winner_model_a+.5*r.winner_tie) for r in d.itertuples()
            if min(cnt[r.model_a],cnt[r.model_b]) >= 20]
    return rows


def nba_panel(root):
    c = ['game_id','year_id','lg_id','is_playoffs','_iscopy','team_id','opp_id','game_result']
    d = pd.read_csv(root/'nbaallelo.csv', usecols=c)
    d = d[(d.year_id == 2013) & (d.lg_id == 'NBA') & (d.is_playoffs == 0) & (d._iscopy == 0)]
    assert d.game_id.is_unique
    return [canon(r.team_id,r.opp_id,float(r.game_result=='W')) for r in d.itertuples()]


def main():
    report = {}
    for name, rows in {'two_player': [('A','B',1.)]*4+[('A','B',.5)],
                       'sparse_bridge': [('A','B',1.)]*2+[('B','C',1.)]*2+[('B','C',0.),('C','D',.5)],
                       'cycle_close': [('A','B',1.),('B','C',1.),('A','C',0.),('A','C',1.),('A','B',.5)]}.items():
        report[name] = solve_board(rows, oracle=True)
    if len(sys.argv)>1:
        root = Path(sys.argv[1]); human,gpt = mt_panel(root)
        for name, rows in [('arena_dev',arena_panel(root)),('mt_h_dev',human),('mt_g_dev',gpt),('nba_2013_dev',nba_panel(root))]:
            report[name] = solve_board(rows)
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
