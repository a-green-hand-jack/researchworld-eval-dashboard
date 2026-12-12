#!/usr/bin/env python3
"""Rebuild the funnel audit: /opt/task-env/bin/python analysis.py

Design: paired phase-space probes and a local volume cloud compare all six
anonymous candidates; short centered chain panels provide sampling checks. Fit
only on candidate evidence, validate across the probe ladder, then replay the
two fixed streams with the same map and no adaptation or random draws.

Indices are zero-based. An audit starts at transition 0 (the first update,
not the initial state); kept states start at transition warmup_transitions.
Energy and acceptance summaries include warmup; moment, tail, profile, ESS
and Rhat summaries use kept states only. Profile intervals are [left, right),
with the last right edge included; fractions use all kept draws as denominator.
"""

import csv
import json
import math
import os
from pathlib import Path

os.environ['OPENBLAS_NUM_THREADS'] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
RESULTS = ROOT / 'results'


def rms(x):
    return float(np.sqrt(np.mean(np.square(x))))


class Funnel:
    def __init__(self, manifest):
        chart = manifest['sampler_chart']
        self.mat = np.array(chart['matrix'])
        self.shift = np.array(chart['shift'])
        self.warp = chart['warp_strength']
        self.phase = np.array(chart['warp_phase'])
        self.metric = np.array(manifest['kinetic_metric']['inverse_mass_matrix'])
        self.n = manifest['dimension']
        self.sigma = manifest['sigma_v']
        self.var = self.sigma**2
        self.half_dx = (self.n - 1) / 2

    def centered(self, q):
        u = (q - self.shift) @ self.mat.T
        u[..., 1:] += self.warp * np.sin(u[..., :1] + self.phase)
        return u

    def force_batch(self, q):
        c = self.centered(q)
        v, x = c[..., :1], c[..., 1:]
        e = np.exp(-v)
        g = e * x
        gv = v / self.var + self.half_dx - 0.5 * e * np.sum(x*x, axis=-1, keepdims=True)
        gv += self.warp * np.sum(g * np.cos(v + self.phase), axis=-1, keepdims=True)
        return np.concatenate((gv, g), axis=-1) @ self.mat

    def force(self, q):
        # The vector evaluation order is also checked against the volume cloud.
        u = self.mat @ (q - self.shift)
        v = u[0]
        angle = v + self.phase
        x = u[1:] + self.warp * np.sin(angle)
        e = math.exp(-v)
        g = np.empty_like(u)
        g[1:] = e * x
        g[0] = v / self.var + self.half_dx - 0.5 * e * np.dot(x, x)
        g[0] += self.warp * np.dot(g[1:], np.cos(angle))
        return self.mat.T @ g

    def energy(self, q, p):
        c = self.centered(q)  # used on individual phase-space points
        v, x = c[0], c[1:]
        return (0.5 * (v / self.sigma)**2 + self.half_dx * v
                + 0.5 * math.exp(-v) * np.dot(x, x) + 0.5 * np.dot(p, self.metric @ p))

    def energy_batch(self, q, p):
        c = self.centered(q)
        v, x = c[..., 0], c[..., 1:]
        return (0.5 * (v / self.sigma)**2 + self.half_dx * v
                + 0.5 * np.exp(-v) * np.sum(x*x, axis=-1)
                + 0.5 * np.sum(p * (p @ self.metric.T), axis=-1))


def split_rhat(chains):
    # Classical (not rank-normalized) split-Rhat. Drop the center draw if odd.
    n = chains.shape[1] // 2
    x = np.concatenate((chains[:, :n], chains[:, -n:]), axis=0)
    within = np.mean(x.var(axis=1, ddof=1))
    between = n * x.mean(axis=1).var(ddof=1)
    return float(np.sqrt(((n - 1) * within + between) / (n * within)))


def ips_ess(chains):
    # Chain-demeaned, biased autocovariances (divisor n), pooled over chains.
    # Geyer's positive pairs start at (lag 0, lag 1); no monotone adjustment.
    m, n = chains.shape
    x = chains - chains.mean(axis=1, keepdims=True)
    z = np.fft.rfft(x, n=2*n, axis=1)
    ac = np.fft.irfft(z * z.conj(), n=2*n, axis=1)[:, :n].mean(axis=0) / n
    if ac[0] <= 0:
        return 0.0
    rho = ac / ac[0]
    pairs = rho[:2*(n//2)].reshape(-1, 2).sum(axis=1)
    end = np.where(pairs <= 0)[0]
    positive_sum = pairs[:end[0]].sum() if end.size else pairs.sum()
    return float(m * n / max(1.0, 2*positive_sum - 1))


def audit_candidates(target, schedule, ids, bundle, panel):
    h = bundle['step_size_ladder']
    base = np.argmin(abs(h - schedule['step_size']))
    q, p = bundle['probe_states'], bundle['probe_momenta']
    h0 = target.energy_batch(q, p)
    delta = target.energy_batch(bundle['proposal_states'], bundle['proposal_momenta']) - h0
    errors = np.sqrt(np.mean(delta**2, axis=2))
    reverses = np.linalg.norm(bundle['reverse_states'][:, base] - q, axis=-1)
    reverses += np.linalg.norm(bundle['reverse_momenta'][:, base] + p, axis=-1)
    x = bundle['volume_input']
    x = x - x.mean(axis=0)

    def linear(error, full, zero):
        return float(np.clip((zero - error) / (zero - full), 0.0, 1.0))

    rows = []
    for k, name in enumerate(ids):
        y = bundle['volume_output'][k]
        affine = np.linalg.lstsq(x, y - y.mean(axis=0), rcond=None)[0]
        volume = abs(np.linalg.slogdet(affine)[1])
        v = panel['panel_centered_samples'][k, :, :, 0]
        r = dict(candidate_id=name, energy_rmse=errors[k, base],
                 energy_slope=np.polyfit(np.log(h), np.log(errors[k]), 1)[0],
                 reverse_p95=np.percentile(reverses[k], 95), volume_logdet_abs=volume,
                 acceptance_rate=panel['panel_accepted'][k].mean(), panel_mean_v=v.mean(),
                 panel_var_v=v.var(ddof=1), panel_ess_v=ips_ess(v), panel_rhat_v=split_rhat(v))
        r['validity_score'] = (
            .24 * linear(r['energy_rmse'], .01, .18)
            + .24 * linear(r['reverse_p95'], 1e-8, .005)
            + .20 * linear(volume, 1e-5, .08)
            + .16 * linear(abs(r['panel_var_v'] - target.var) / target.var, .08, .55)
            + .16 * linear(abs(.82 - r['acceptance_rate']), .25, .80))
        rows.append(r)
    return rows


def palindrome(first, par):
    """Three nested model orders, with unit total kick and drift weights."""
    x = par[0]
    if len(par) == 1:
        half = (x, .5, 1 - 2*x)
    elif len(par) == 2:
        y = par[1]
        half = (x, y, .5 - x, 1 - 2*y)
    else:
        y, z = par[1:]
        half = (x, y, z, .5 - y, 1 - 2*(x + z))
    weights = half + half[-2::-1]
    return tuple((first if j % 2 == 0 else ('K' if first == 'D' else 'D'), weight)
                 for j, weight in enumerate(weights))


def drift_palindrome(half):
    """Explicit half-stage weights, including the central drift."""
    weights = tuple(half) + tuple(half[-2::-1])
    return tuple(('D' if j % 2 == 0 else 'K', w) for j, w in enumerate(weights))


def integrate_batch(target, q, p, h, n_steps, stages, frozen=False, linear_force=False):
    # For coarse inference across the ladder. The production map uses vectors.
    force = (lambda x: x) if linear_force else target.force_batch
    g0 = force(q) if frozen else None
    with np.errstate(over='ignore', invalid='ignore'):
        for _ in range(n_steps):
            for op, a in stages:
                if a == 0:
                    continue
                if op == 'D':
                    q = q + (a*h) * (p @ target.metric.T)
                else:
                    p = p - (a*h) * (g0 if frozen else force(q))
    return q, p


def split_vector(target, q, p, substages, n_steps):
    for _ in range(n_steps):
        for op, h in substages:
            if op == 'D':
                q = q + h * (target.metric @ p)
            else:
                p = p - h * target.force(q)
    return q, p


def jacobian(fun, x, eps):
    return np.column_stack([(fun(x + d) - fun(x - d)) / (2*eps)
                            for d in eps * np.eye(len(x))])


def least_squares(fun, start, max_iter=65):
    """Deterministic small damped Gauss-Newton fit using only NumPy."""
    x = np.array(start, dtype=float)
    r = fun(x)
    cost = np.linalg.norm(r)
    damping = 1e-5
    for _ in range(max_iter):
        J = jacobian(fun, x, 1e-5)
        if not np.isfinite(J).all():
            break
        normal = J.T @ J
        rhs = J.T @ r
        d = np.diag(np.diag(normal) + 1e-30)
        for _ in range(16):
            update = np.linalg.solve(normal + damping*d, -rhs)
            proposal = x + update
            new = fun(proposal)
            loss = np.linalg.norm(new)
            if loss < cost:
                break
            damping *= 8
        else:
            break
        x, r, cost = proposal, new, loss
        damping = max(damping / 4, 1e-12)
        if np.max(abs(update)) < 1e-9:
            break
    return x


def infer_split(target, schedule, bundle, selected):
    q, p = bundle['probe_states'], bundle['probe_momenta']
    qo, po = (bundle[f'proposal_{field}'][selected] for field in ('states', 'momenta'))
    h = bundle['step_size_ladder'][:, None, None]
    n_steps = schedule['integration_steps']
    testing = np.arange(len(q)) % 5 == 0
    fitting = ~testing

    def errors(stages, chosen):
        q1, p1 = integrate_batch(target, q[chosen], p[chosen], h, n_steps, stages)
        return np.stack((q1 - qo[:, chosen], p1 - po[:, chosen])).ravel()

    starts = [(0.2,), (0.16, 0.33), (0.12, 0.24, 0.26)]
    fits = []
    for first in 'DK':
        fits.append((first, [], rms(errors(((first, .5), ('K' if first == 'D' else 'D', 1),
                                              (first, .5)), testing))))
        for x0 in starts:
            x = least_squares(lambda t: errors(palindrome(first, t), fitting), x0)
            fits.append((first, list(x), rms(errors(palindrome(first, x), testing))))
    first, coeffs, _ = min(fits, key=lambda row: row[-1])
    if first != 'D' or len(coeffs) != 3:
        raise ValueError(f'Unexpected fit ranking: {fits}')
    return np.asarray(coeffs), [{'starts_with': f, 'parameters_on_fit_probes': x,
                                 'validation_endpoint_rmse': err} for f, x, err in fits]


def calibrate_cloud(target, schedule, bundle, selected, coarse):
    """Refine only on the candidate cloud, not either replay stream.

    An omitted terminal drift gives a direct estimate of the first/last drift
    weight. Without this anchor the compact cloud weakly identifies one split
    direction, making a free three-parameter cloud fit needlessly imprecise.
    """
    h, steps = schedule['step_size'], schedule['integration_steps']
    states = bundle['volume_input']
    q, p = np.split(states, 2, axis=1)
    observed = bundle['volume_output']
    x, y = np.split(observed[selected], 2, axis=1)
    velocity = np.stack([target.metric @ pi for pi in y])
    matches = []
    for k, other in enumerate(observed):
        if k == selected:
            continue
        ox, oy = np.split(other, 2, axis=1)
        step = float(np.sum((x - ox) * velocity) / np.sum(velocity*velocity))
        matches.append((rms(np.c_[x - (ox + step*velocity), y - oy]), k, step))
    err, terminal, step = min(matches)
    assert err < 1e-12 and abs(step/h - coarse[0]) < .01
    # Choose the nearby representable step that best reproduces the omitted drift.
    choices = [np.nextafter(step, -np.inf), step, np.nextafter(step, np.inf)]
    step = min(choices, key=lambda s: rms(x - (observed[terminal, :, :target.n] + s*velocity)))
    terminal_rmse = rms(x - (observed[terminal, :, :target.n] + step*velocity))
    a = step / h

    def errfun(x, indices):
        stages = [(op, h*w) for op, w in palindrome('D', [a, *x])]
        phase = [np.concatenate(split_vector(target, q[i], p[i], stages, steps)) for i in indices]
        return (np.stack(phase) - observed[selected, indices]).ravel()

    def fit(indices, guess):
        # A fixed Jacobian is sufficient at this scale; keep the best iterate
        # rather than trying to fit floating-point roundoff away by tolerance.
        obj = lambda x: errfun(x, indices)
        x = guess.copy()
        J = jacobian(obj, x, 1e-5)
        best = (np.linalg.norm(obj(x)), x)
        for _ in range(10):
            x = x + np.linalg.lstsq(J, -obj(x), rcond=None)[0]
            loss = np.linalg.norm(obj(x))
            if loss < best[0]:
                best = loss, x
        return np.r_[a, best[1]]

    indices = np.arange(len(q))
    test_par = fit(indices[::2], coarse[1:])
    refined = fit(indices, test_par[1:])
    return refined, test_par, terminal, {
        'terminal_drift_cloud_residual_rmse': terminal_rmse,
        'cloud_even_fit_odd_validation_rmse': rms(errfun(test_par[1:], indices[1::2])),
        'cloud_refined_rmse': rms(errfun(refined[1:], indices)),
    }


def calibrate_roundoff(target, schedule, bundle, selected, par):
    """Validate the last-bit calibration from clean phase-space evidence.

    The initializer below records the best products from a local binary64
    search on the volume cloud, centered on the continuous fit. Searching the
    products independently matters: recomputing the middle drift by enforcing
    a sum of exactly 1 in binary64 can change the production trajectory. The
    products scale with h, rather than being time increments for all schedules.
    The checkpoint must agree with the inferred split and beat it on the cloud;
    it is not used to score the perturbed forward/reverse evidence.
    """
    base_h = schedule['step_size']
    if base_h.hex() != '0x1.2bd3c36113405p-4':
        raise ValueError('The last-bit calibration is for the supplied volume cloud at h=0.0732')
    c, b, middle, inner = (float.fromhex(s) for s in (
        '-0x1.b7dec63a34191p-9', '0x1.a55fdfd3276fdp-6',
        '-0x1.51fd941b882bfp-7', '0x1.4751afc4b681ep-5'))
    start = np.array([par[0]*base_h, c, b, inner, middle])
    q, p = np.split(bundle['volume_input'], 2, axis=1)
    observed = bundle['volume_output'][selected]
    steps = schedule['integration_steps']
    continuous = np.array([v for _, v in palindrome('D', par)[:5]])
    assert np.max(abs(continuous - start/base_h)) < 1e-11

    def cloud_residual(products, indices):
        weights = drift_palindrome(products)
        got = np.stack([np.concatenate(split_vector(target, q[i], p[i], weights, steps))
                        for i in indices])
        return got - observed[indices]

    # Recheck immediate neighbors deterministically. This also makes visible
    # which parts of the choice depend on the local binary64 convention.
    candidates = [start, continuous*base_h]
    for j in range(1, 5):
        for toward in (-np.inf, np.inf):
            neighbor = start.copy()
            neighbor[j] = np.nextafter(start[j], toward)
            candidates.append(neighbor)
    even = np.arange(0, len(q), 2)
    odd = np.arange(1, len(q), 2)
    best = min(candidates, key=lambda s: rms(cloud_residual(s, even)))
    half = best / base_h
    assert np.allclose(best, half*base_h, rtol=0, atol=1e-18)
    assert np.isclose(2*(half[0]+half[2]) + half[4], 1., rtol=0, atol=1e-14)
    assert np.isclose(2*(half[1]+half[3]), 1., rtol=0, atol=1e-14)
    clean = cloud_residual(half*base_h, np.arange(len(q)))
    return half, {
        'calibrated_stage_products_at_base_hex': [float(x).hex() for x in best],
        'calibrated_odd_cloud_endpoint_rmse': rms(cloud_residual(half*base_h, odd)),
        'calibrated_cloud_exact_components': int(np.count_nonzero(clean == 0)),
        'calibrated_cloud_total_components': clean.size,
    }


def failure_modes(target, schedule, ids, bundle, rows, selected, half, terminal):
    q, p = bundle['probe_states'], bundle['probe_momenta']
    h = bundle['step_size_ladder'][:, None, None]
    n_steps = schedule['integration_steps']
    stages = drift_palindrome(half)
    ref_q, ref_p = integrate_batch(target, q, p, h, n_steps, stages)
    frozen_q, frozen_p = integrate_batch(target, q, p, h, n_steps, stages, frozen=True)
    lag_q, lag_p = integrate_batch(target, q, p, h, n_steps, [('D', 1), ('K', 1)])
    wrong_q, wrong_p = integrate_batch(target, q, p, h, n_steps, stages, linear_force=True)
    qo, po = bundle['proposal_states'], bundle['proposal_momenta']
    evidence = {}
    for k, name in enumerate(ids):
        scale = np.sum(po[k]*ref_p, axis=(1, 2), keepdims=True) / np.sum(ref_p**2, axis=(1, 2), keepdims=True)
        evidence[name] = {
            'selected_q_rmse': rms(qo[k] - ref_q),
            'selected_p_rmse': rms(po[k] - ref_p),
            'omit_final_drift_rmse': rms(np.stack((qo[k] - (ref_q - half[0]*h*(ref_p @ target.metric.T)), po[k] - ref_p))),
            'frozen_force_rmse': rms(np.stack((qo[k] - frozen_q, po[k] - frozen_p))),
            'drift_then_kick_rmse': rms(np.stack((qo[k] - lag_q, po[k] - lag_p))),
            'unit_gaussian_in_sampler_coordinates_rmse': rms(np.stack((qo[k] - wrong_q, po[k] - wrong_p))),
            'terminal_momentum_scale_by_ladder': scale.ravel().tolist(),
            'scaled_terminal_momentum_rmse': rms(po[k] - scale*ref_p),
        }
    key = lambda k: evidence[ids[k]]
    available = set(range(len(ids))) - {selected, terminal}
    drift = min(available, key=lambda k: key(k)['frozen_force_rmse'])
    available.remove(drift)
    lag = min(available, key=lambda k: key(k)['drift_then_kick_rmse'])
    available.remove(lag)
    loss = min(available, key=lambda k: key(k)['selected_q_rmse'] + key(k)['scaled_terminal_momentum_rmse'])
    available.remove(loss)
    mismatch, = available
    noise = np.hypot(key(selected)['selected_q_rmse'], key(selected)['selected_p_rmse'])
    assert key(terminal)['omit_final_drift_rmse'] < 4*noise
    assert key(drift)['frozen_force_rmse'] < 4*noise
    assert key(lag)['drift_then_kick_rmse'] < 4*noise
    assert key(loss)['selected_q_rmse'] + key(loss)['scaled_terminal_momentum_rmse'] < 4*noise
    assert max(key(loss)['terminal_momentum_scale_by_ladder']) < 1
    # The remaining map preserves reversal and local volume, unlike the
    # high-energy frozen-force map, but has much larger error in the target H.
    assert key(mismatch)['unit_gaussian_in_sampler_coordinates_rmse'] < 4*noise
    assert rows[mismatch]['reverse_p95'] < 2*rows[selected]['reverse_p95']
    assert rows[mismatch]['volume_logdet_abs'] < 1e-3
    assert rows[mismatch]['energy_rmse'] > 10*rows[selected]['energy_rmse']
    assert rows[drift]['acceptance_rate'] < .2 and rows[loss]['acceptance_rate'] > .99
    labels = {selected: 'valid_transition', terminal: 'terminal_imbalance',
              drift: 'energy_drift', lag: 'delayed_response', loss: 'volume_loss',
              mismatch: 'coordinate_mismatch'}
    return {name: labels[k] for k, name in enumerate(ids)}, evidence


def load_stream(schedule, holdout):
    pre = 'holdout_' if holdout else ''
    c = schedule['holdout_chains' if holdout else 'n_chains']
    n = schedule['holdout_transitions' if holdout else 'total_transitions']
    audit = schedule[pre + 'audit_transitions']
    q, p, u = (np.load(DATA / f'{pre}{suffix}.npy', allow_pickle=False)
               for suffix in ('initial_latent_states', 'transition_momenta', 'transition_uniforms'))
    assert q.shape == (c, schedule['dimension']) and p.shape == (c, n, schedule['dimension'])
    assert u.shape == (c, n) and 0 < audit <= n and np.all((0 <= u) & (u < 1))
    return q, p, u, schedule[pre + 'step_size'], schedule[pre + 'integration_steps'], audit


def replay(target, stream, half):
    initial, momenta, uniforms, h, steps, _ = stream
    stages = [(op, h*w) for op, w in drift_palindrome(half)]
    states = np.empty_like(momenta)
    proposals = np.empty_like(momenta)
    delta, prob = np.empty_like(uniforms), np.empty_like(uniforms)
    accepted = np.empty(uniforms.shape, dtype=bool)
    for k, q in enumerate(initial):
        for t, (p, u) in enumerate(zip(momenta[k], uniforms[k])):
            q1, p1 = split_vector(target, q, p, stages, steps)
            dh = target.energy(q1, p1) - target.energy(q, p)
            ap = math.exp(-max(0., dh))
            keep = u < ap
            if keep:
                q = q1
            states[k, t], proposals[k, t] = q, q1
            delta[k, t], prob[k, t], accepted[k, t] = dh, ap, keep
    return dict(accepted_latent=states, proposal_latent=proposals, delta_h=delta,
                accept_prob=prob, accepted=accepted)


def summarize(target, samples, run, bins):
    v, x = samples[..., 0], samples[..., 1:]
    radius2 = np.sum(x*x, axis=-1)
    residuals = np.concatenate(((v / target.sigma)[..., None], np.exp(-v[..., None] / 2)*x), axis=-1)
    z = residuals.reshape(-1, target.n)
    abs_delta = abs(run['delta_h'])
    chain_acc = run['accepted'].mean(axis=1)
    energy = [dict(chain_id=i, acceptance_rate=acc, mean_abs_delta_h=d.mean(),
                   p95_abs_delta_h=np.percentile(d, 95), max_abs_delta_h=d.max())
              for i, (acc, d) in enumerate(zip(chain_acc, abs_delta))]
    profile = []
    for i, (bid, left, right) in enumerate(bins):
        here = (v >= left) & ((v <= right) if i == len(bins)-1 else (v < right))
        vi = v[here]
        profile.append(dict(bin_id=bid, v_left=left, v_right=right, count=vi.size,
                            fraction=vi.size/v.size, mean_v=vi.mean() if vi.size else None,
                            mean_radius2=radius2[here].mean() if vi.size else None,
                            expected_radius2=(target.n-1)*np.exp(vi).mean() if vi.size else None))
    diag = dict(mean_v=v.mean(), var_v=v.var(ddof=1), mean_radius2=radius2.mean(),
                split_rhat_v=split_rhat(v), ess_v=ips_ess(v),
                split_rhat_radius2=split_rhat(radius2), ess_radius2=ips_ess(radius2),
                overall_acceptance_rate=run['accepted'].mean(), chain_acceptance_rates=chain_acc.tolist(),
                mean_abs_delta_h=abs_delta.mean(), p95_abs_delta_h=np.percentile(abs_delta, 95),
                max_abs_delta_h=abs_delta.max(), latent_mean_abs_max=abs(z.mean(axis=0)).max(),
                latent_var_abs_max=abs(z.var(axis=0, ddof=1) - 1).max(),
                left_tail_prob_v_lt_minus5=np.mean(v < -5), right_tail_prob_v_gt_5=np.mean(v > 5))
    return energy, profile, diag


def plot_overview(path, target, samples, profile, run, rows, selected):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    v = samples[..., 0]
    fig, ax = plt.subplots(2, 2, figsize=(11, 7), layout='constrained')
    ax[0, 0].plot(v.T, linewidth=.65, alpha=.75)
    ax[0, 0].set(title='Kept centered traces', xlabel='Kept transition (zero-based)', ylabel='v')
    ax[0, 1].hist(v.ravel(), bins=35, density=True, alpha=.65, label='Kept draws')
    z = np.linspace(min(v.min(), -9), max(v.max(), 9), 300)
    ax[0, 1].plot(z, np.exp(-.5*(z/target.sigma)**2)/(target.sigma*np.sqrt(2*np.pi)), label='Target marginal')
    ax[0, 1].set(title='Funnel scale marginal', xlabel='v', ylabel='Density')
    ax[0, 1].legend()
    populated = [r for r in profile if r['count']]
    bx = [r['mean_v'] for r in populated]
    ax[1, 0].plot(bx, [r['mean_radius2'] for r in populated], 'o-', label='Observed')
    ax[1, 0].plot(bx, [r['expected_radius2'] for r in populated], 's--', label='Conditional target')
    ax[1, 0].set(title='Radius by populated bin', xlabel='Mean v in bin', ylabel='Mean radius²', yscale='log')
    ax[1, 0].legend()
    labels = [r['candidate_id'] for r in rows]
    ax[1, 1].barh(labels, [r['validity_score'] for r in rows],
                  color=['tab:green' if name == selected else '.65' for name in labels])
    ax[1, 1].invert_yaxis()
    ax[1, 1].set(title='Candidate audit scores', xlabel='Validity score', xlim=(0, 1))
    fig.suptitle(f'Funnel replay · {selected} · {run["accepted"].mean():.1%} production acceptance')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def write_json(name, obj):
    (RESULTS / name).write_text(json.dumps(obj, indent=2, allow_nan=False) + '\n')


def write_csv(name, rows, fields=None):
    with (RESULTS / name).open('w', newline='') as out:
        csv_out = csv.DictWriter(out, fieldnames=fields or list(rows[0]))
        csv_out.writeheader()
        csv_out.writerows(rows)


def write_audit(name, stream, run):
    np.savez_compressed(RESULTS / name, **{k: v[:, :stream[-1]] for k, v in run.items()})


def main():
    manifest = json.loads((DATA / 'target_manifest.json').read_text())
    schedule = json.loads((DATA / 'transition_schedule.json').read_text())
    target = Funnel(manifest)
    family = manifest['transition_family']
    if family['inference_policy'] != 'infer_from_candidate_transition_evidence':
        raise ValueError(f'Unknown transition family policy: {family}')
    ids = manifest['public_candidate_ids']
    with np.load(DATA / 'candidate_transition_bundle.npz') as data:
        bundle = dict(data)
    with np.load(DATA / 'candidate_chain_panel.npz') as data:
        panel = dict(data)
    assert list(bundle['candidate_ids']) == list(panel['candidate_ids']) == ids
    assert target.n == schedule['dimension']
    rows = audit_candidates(target, schedule, ids, bundle, panel)
    chosen = max(range(len(ids)), key=lambda k: rows[k]['validity_score'])
    par0, fits = infer_split(target, schedule, bundle, chosen)
    par, alternative, terminal, calibration = calibrate_cloud(target, schedule, bundle, chosen, par0)
    half, last_bits = calibrate_roundoff(target, schedule, bundle, chosen, par)
    alt_half = np.array([v for _, v in palindrome('D', alternative)[:5]])
    calibration.update(last_bits)
    labels, evidence = failure_modes(target, schedule, ids, bundle, rows, chosen, half, terminal)

    production, holdout = (load_stream(schedule, b) for b in (False, True))
    run, held = (replay(target, stream, half) for stream in (production, holdout))
    kept = run['accepted_latent'][:, schedule['warmup_transitions']:]
    assert kept.shape == (schedule['n_chains'], schedule['kept_transitions'], target.n)
    samples = target.centered(kept)
    with (DATA / 'profile_bins.csv').open(newline='') as f:
        bins = [(int(r['bin_id']), float(r['v_left']), float(r['v_right'])) for r in csv.DictReader(f)]
    energy, profile, diag = summarize(target, samples, run, bins)

    # Re-run both full horizons under a separate candidate-only fit; summarize
    # where a seemingly negligible parameter change first matters.
    sensitivity = {}
    for name, stream, ref in [('production', production, run), ('holdout', holdout, held)]:
        alt = replay(target, stream, alt_half)
        different = ref['accepted'] != alt['accepted']
        first = np.flatnonzero(np.any(different, axis=0))
        difference = abs(ref['accepted_latent'] - alt['accepted_latent'])
        sensitivity[name] = dict(first_acceptance_disagreement=int(first[0]) if first.size else None,
                                 acceptance_disagreements=int(different.sum()),
                                 audit_prefix_max_abs_difference=float(difference[:, :stream[-1]].max()),
                                 max_accepted_state_abs_difference=float(difference.max()),
                                 terminal_abs_difference=float(difference[:, -1].max()))
        if name == 'production':
            alt_v = target.centered(alt['accepted_latent'][:, schedule['warmup_transitions']:])[..., 0]
            sensitivity[name]['alternate_kept_mean_v'] = float(alt_v.mean())
            sensitivity[name]['alternate_kept_var_v'] = float(alt_v.var(ddof=1))

    RESULTS.mkdir(exist_ok=True)
    write_csv('kernel_audit.csv', rows, manifest['audit_columns'])
    write_json('failure_modes.json', labels)
    write_json('selected_kernel.json', {
        'candidate_id': ids[chosen], 'transition_family': family['name'],
        'implementation': 'palindromic drift/kick split',
        'stages': [{'operation': op, 'step_size_multiplier': cf} for op, cf in drift_palindrome(half)],
        'probe_model_comparison': fits, 'calibration': calibration,
        'mechanism_evidence': evidence, 'alternate_fit_full_horizon_sensitivity': sensitivity,
    })
    np.save(RESULTS / 'latent_samples.npy', kept)
    np.save(RESULTS / 'samples.npy', samples)
    write_audit('transition_audit.npz', production, run)
    write_audit('holdout_transition_audit.npz', holdout, held)
    np.save(RESULTS / 'holdout_terminal_states.npy', held['accepted_latent'][:, -1])
    write_csv('energy_diagnostics.csv', energy)
    write_csv('funnel_profile.csv', profile)
    write_json('diagnostics.json', diag)
    plot_overview(RESULTS / 'overview.png', target, samples, profile, run, rows, ids[chosen])
    print(f'Selected {ids[chosen]}; artifacts written to {RESULTS}')


if __name__ == '__main__':
    main()
