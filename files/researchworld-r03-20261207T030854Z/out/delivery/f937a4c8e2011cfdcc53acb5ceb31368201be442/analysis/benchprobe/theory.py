"""Known-truth controls (constructed results; not leaderboard evidence)."""
from itertools import combinations
from pathlib import Path
import argparse

import numpy as np
from scipy.linalg import qr

from .decoders import Gaussian, LowRank, decomposed_mse, family_weights, moments, covariance
from .policies import greedy_nominal, greedy_risk, comparable_portfolio
from .extract import dump
from .splits import token


def realized_fit(x, family):
    mu, c, _ = moments(x, family)
    s, _ = covariance(c, 0.)
    return Gaussian(mu, s, 0.)


def run():
    rng = np.random.default_rng(token('known-moments', 1))
    p = np.eye(4)
    p[0, 1] = p[1, 0] = .9
    p[2, 3] = p[3, 2] = .6
    q = p.copy()
    q[0, 1] = q[1, 0] = -.9
    mu = np.zeros(4)
    fp = Gaussian(mu, p, 0.)
    target = [1, 3]
    matched = greedy_nominal(fp, [0, 2], target, 1)[0][1]
    assert matched == (0,)
    record = {}
    mean_shift = np.array([.17, -.26, -.13, .09])
    for name, cm, matrix in [('matched', mu, p), ('reversal', mu, q), ('reversal_plus_mean', mean_shift, q)]:
        z = rng.multivariate_normal(cm, matrix, size=400_000)
        arms = []
        for b in [0, 2]:
            preds = fp.predict([b], z[:, [b]])[:, target]
            losses = ((preds - z[:, target])**2).mean(1)
            theory = decomposed_mse(mu, p, cm, matrix, [b], target)
            measured = losses.mean()
            sem = losses.std(ddof=1)/np.sqrt(len(z))
            assert abs(measured-sum(theory)) < 5*sem
            arms.append({'probe': b, 'terms': theory.tolist(), 'raw_mse_predicted': sum(theory),
                         'raw_mse_simulated': float(measured), 'mc_se': float(sem), 'n': len(z)})
        record[name] = arms
    assert record['matched'][0]['raw_mse_predicted'] < record['matched'][1]['raw_mse_predicted']
    assert record['reversal'][0]['raw_mse_predicted'] > record['reversal'][1]['raw_mse_predicted']
    # Equal within-family support. Most histories have the adverse edge in *both* 
    # directions, while the second edge is stable. The first edge has a large marginal
    # gain in the pooled model when one of the high-variance adverse families dominates
    # its covariance; family-weighted clipped validation can detect its fragility.
    # A separate exact constructed cross-fit scorer check below exercises that choice directly.
    d = np.diag([1., .36, .04])
    xx = rng.multivariate_normal(np.zeros(3), d, 400_000)
    z = Gaussian(np.zeros(3), d, 0.)
    comp = []
    for b in [0, 2]:
        remain = [t for t in range(3) if t != b]
        yy = xx[:, remain]
        mean_loss = float((yy**2).mean())
        pred_loss = float(((yy - z.predict([b], xx[:, [b]])[:, remain])**2).mean())
        assert pred_loss == mean_loss
        comp.append({'probe': b, 'targets': remain, 'mean_full_mse': float((xx**2).mean()),
                     'mean_target_mse': mean_loss, 'prediction_mse': pred_loss,
                     'incremental_prediction_mse': mean_loss-pred_loss})
    assert comp[0]['prediction_mse'] < comp[1]['prediction_mse']
    record['independent'] = comp

    # Fit each fold on other genuinely distinct historical families. Five agree with
    # the first correlation and one high-amplitude family reverses it; lower Gaussian
    # trace does not certify lower out-of-family clipped loss.
    hist = []
    for j in range(6):
        p_j = p.copy() if j != 5 else q.copy()
        sd = np.array([.28,.28,.13,.13]) * (.95 if j != 5 else 1.45)
        yy = np.clip(.5 + rng.multivariate_normal(mu, sd[:, None] * p_j * sd, 2400), 0., 1.)
        hist.append(yy)
    all_x = np.concatenate(hist)
    fid = np.repeat(np.arange(len(hist)), len(hist[0]))
    gf = realized_fit(all_x, fid)
    folds = []
    for j in range(len(hist)):
        keep = fid != j
        folds.append((realized_fit(all_x[keep], fid[keep]), hist[j], np.full(len(hist[j]), 1/(len(hist)*len(hist[j])))))
    trace_sel, trace_log = greedy_nominal(gf, [0, 2], target, 1)
    xf_sel, xf_log = greedy_risk(folds, [0, 2], target, 4, 1)
    record['adverse_historical_families'] = {'n_families': len(hist), 'rows_per_family': len(hist[0]),
        'nominal_probe': trace_sel[1][0], 'cross_fitted_probe': xf_sel[1][0],
        'trace_drops': trace_log[0]['trace_drop'], 'cross_fitted_clipped_mse': xf_log[0]['clipped_mse']}
    assert trace_sel[1] != xf_sel[1]

    # Computing traces and clipped validation losses by independent repeated direct solves.
    amat = rng.normal(size=(9, 9))
    cov = amat @ amat.T + .2 * np.eye(9)
    gf = Gaussian(rng.uniform(.3, .7, size=9), cov, 0.)
    y = rng.uniform(0., 1., size=(37,9))
    w = family_weights(np.arange(37)//3)
    val = [(gf, y, w)]
    xyz, log = greedy_risk(val, range(9), None, 9, 4)
    nom, _ = greedy_nominal(gf, range(9), None, 4)
    a, b, both = comparable_portfolio(9, gf, val, list(range(9)), None, nom, xyz, 4, 'fixture', 'direct')
    risks_diff, nom_diff = [], []
    for k in range(1, 5):
        for j, s in enumerate(both[k-1]['subsets']):
            ix = tuple(t for t in range(9) if t not in s)
            coeff = np.linalg.solve(cov[np.ix_(s, s)], cov[np.ix_(s, ix)])
            pred = gf.mu[list(ix)] + (y[:,s] - gf.mu[list(s)]) @ coeff
            mse = w @ ((np.clip(pred, 0., 1.)-y[:,ix])**2).mean(1)
            trace = np.mean(np.diag(cov)[list(ix)]-np.sum(cov[np.ix_(s,ix)]*coeff,axis=0))
            risks_diff.append(abs(mse-both[k-1]['crossfit_clipped_mse'][j]))
            nom_diff.append(abs(trace-both[k-1]['nominal_mse'][j]))
        for s, value in zip(log[k-1]['candidates'], log[k-1]['clipped_mse']):
            used = xyz[k-1] + (s,)
            ix = tuple(t for t in range(9) if t not in used)
            coefficients = np.linalg.solve(cov[np.ix_(used, used)], cov[np.ix_(used, ix)])
            pred = gf.mu[list(ix)] + (y[:,used] - gf.mu[list(used)]) @ coefficients
            mse = w @ ((np.clip(pred, 0., 1.) - y[:,ix])**2).mean(1)
            risks_diff.append(abs(mse-value))
    assert max(risks_diff) < 1e-12 and max(nom_diff) < 1e-12
    record['direct_solve'] = {'max_clipped_mse_error': max(risks_diff), 'max_nominal_trace_error_per_target': max(nom_diff),
                              'independent_clipped_mse_pairs': len(risks_diff), 'independent_trace_pairs': len(nom_diff)}
    # Strict greedy-vs-exhaustive counterexample found in a fixed synthetic SPD stream.
    for _ in range(500):
        a0 = rng.normal(size=(5, 5))
        c0 = a0 @ a0.T + .1*np.eye(5)
        g0 = Gaussian(np.zeros(5), c0, .0)
        g, _ = greedy_nominal(g0, range(5), None, 2)
        all_losses = {s: float(np.trace(g0.conditional(s))) for s in combinations(range(5),2)}
        best = min(all_losses, key=all_losses.__getitem__)
        gg = tuple(sorted(g[2]))
        if all_losses[gg] - all_losses[best] > .15:
            record['greedy_counterexample'] = {'covariance': c0.tolist(), 'greedy': g[2], 'global': best,
                                               'greedy_sum_trace': all_losses[gg], 'global_sum_trace': all_losses[best]}
            break
    assert 'greedy_counterexample' in record
    v = np.array([[2., 0.], [0., 1.], [1., 0.], [0., .9]])
    lr = LowRank(np.zeros(4), v, 1., 2, .0)
    sel, tr = lr.probes(range(4), 4)
    assert sel[3] == (0,1,3)
    assert tuple(qr(v.T, pivoting=True)[2][:2]) == sel[2]
    v0 = np.empty((4,0))
    zero = LowRank(np.zeros(4), v0, 1., 0, .0)
    assert zero.probes(range(4), 4)[0][4] == (0,1,2,3)
    assert (zero.predict([1], np.ones((7,1))) == 0.).all()
    record['low_rank_qr'] = {'probe_prefixes': sel, 'trace': tr, 'rank_zero_path': zero.probes(range(4), 4)[0]}
    return record


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    dump(a.out, run())
