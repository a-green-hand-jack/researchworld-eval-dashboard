"""Train only on sources, query target panels, then score complete held-out rows."""
from __future__ import annotations

# Single BLAS/OpenMP thread per independent benchmark process.
import os
for flag in ('OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'OMP_NUM_THREADS', 'BLIS_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[flag] = '1'

import argparse
from collections import Counter
import json
from pathlib import Path
import time

import numpy as np

from dataio import OPEN, HELM, balance, inner_groups, load_scores, panels, rng, verify_or_fetch
from models import anchors, fit_irt, forward_items, pirt, ridge_fit, single_thread, target_ability
from sampling import (MODES, POWERS, allocate, analytic_variances, estimate, independent_sample,
                      learn_design, pair_indices, replay_moments, strata)

DIMS = (1, 4, 8)
THETA_PEN = (.25, 1., 4.)
RIDGE_PEN = (.01, .1, 1., 10., 100.)
BUDGETS = (16, 32, 64)


def h_fine(b):
    return min(8, (b-b//3)//2)


def h_coarse(b):
    return max(2, h_fine(b)//2)


def seed(*k):
    return int(rng(*k).integers(2**31))


def gp_weight(sigma2, bias, b, *, cluster=True):
    numer = bias**2
    denom = numer + sigma2/(b*(4 if cluster else 1))
    return numer / denom if denom else 0.


def sigma2(source):
    """Locked gp-IRT variance axis: sample variance across source rows, averaged over items."""
    return source.var(axis=0, ddof=1).mean()


def train_design(source, groups, src_ids, budgets, key, *, irt_steps=240):
    """3 cross-fitted source-only folds, with model choice, gp bias and audit replay."""
    t0 = time.monotonic()
    n = source.shape[1]
    inner_map = balance({g: [v] for g, v in Counter(groups.tolist()).items()}, 3, ('inner', *key))
    folds = np.array([inner_map[g] for g in groups])
    # Inner fits share the same held-out rows across dimensions/penalties and candidates.
    bank = []
    diagnostics = []
    inner_splits = []
    bsel = 32
    for f in range(3):
        tr, va = source[folds != f], source[folds == f]
        inner_splits.append({'train': src_ids[folds != f].tolist(), 'validate': src_ids[folds == f].tolist()})
        ref = va.mean(axis=1)
        half = rng('gp-half', *key, f).permutation(n)
        half_t, half_v = half[:n//2], half[n//2:]
        options = {}
        for dim in DIMS:
            item, fit = fit_irt(tr, dim, seed('fit', *key, f, dim), steps=irt_steps)
            diagnostics.append(dict(fold=f, **fit))
            item_ids, w, _ = anchors(item.features(), bsel, seed('irt-anchors', *key, f, bsel))
            raw = va[:, item_ids] @ w
            rest_mean = va[:, half_v].mean(axis=1)
            for penalty in THETA_PEN:
                ability = target_ability(item, half_t, va[:, half_t], penalty)
                bias = np.abs(item.probabilities(ability, half_v).mean(axis=1) - rest_mean)
                p = pirt(item, item_ids, va[:, item_ids], penalty)
                options[dim, penalty] = (item, bias, p, raw)
        bank.append((tr, va, ref, sigma2(tr), options))
    validation = []
    for dim in DIMS:
        for penalty in THETA_PEN:
            combo = (dim, penalty)
            folds_loss = []
            bias = float(np.concatenate([row[4][combo][1] for row in bank]).mean())
            for _, _, ref, _, options in bank:
                _, _, p, _ = options[combo]
                folds_loss.extend((p - ref)**2)
            validation.append((float(np.mean(folds_loss)), dim, penalty, bias))
    _, dim, penalty, bias = min(validation)
    outer, fit = fit_irt(source, dim, seed('fit', *key, 'outer', dim), steps=irt_steps)
    diagnostics.append(dict(fold='outer', **fit))
    moments, ridge_loss = {}, {}
    replays = []
    for b in budgets:
        hs = [h_fine(b)] + ([h_coarse(b)] if b in (16, 32) else [])
        sums = {h: np.zeros((len(POWERS), 2, h)) for h in hs}
        den_a, den_g = 0, 0
        ridge_loss[b] = {k: np.zeros(len(RIDGE_PEN)) for k in ('ridge_anchor', 'ridge_forward')}
        for f, (tr, va, ref, _, options) in enumerate(bank):
            item = options[dim, penalty][0]
            diff = tr.mean(axis=0)
            c = b//3
            core, _, _ = anchors(item.features(), c, seed('irt-core', *key, f, b))
            ability = target_ability(item, core, va[:, core], penalty)
            imputed = item.probabilities(ability)
            ii, jj, near, ties, fallback = pair_indices(va.sum(axis=1), n, fallback=True)
            den_a += len(va)
            den_g += len(ii)
            replays.append(dict(budget=b, fold=f, rows=len(va), near_pairs=near,
                                used_pairs=len(ii), exact_ties=ties, pooled_all_nontied=fallback))
            for h in hs:
                bins = strata(diff, core, h)
                sums[h] += replay_moments(va, imputed, bins, (ii, jj))
            ib, _, _ = anchors(item.features(), b, seed('irt-anchors', *key, f, b))
            for k, items in [('ridge_anchor', ib), ('ridge_forward', forward_items(tr, b))]:
                offset, coef = ridge_fit(tr, items, RIDGE_PEN)
                pred = va[:, items] @ coef + offset
                ridge_loss[b][k] += np.square(pred - ref[:, None]).sum(axis=0)
        for h in hs:
            sums[h][:, 0] /= den_a
            sums[h][:, 1] /= max(1, den_g)
        moments[b] = sums
    diag = dict(dim=dim, ability_penalty=penalty, bias_mae_half_items=bias, item_variance=sigma2(source), irt_steps=irt_steps,
                pirt_validation_b32=[dict(mse=x, dim=d, ability_penalty=p, bias_mae=v) for x,d,p,v in validation],
                fits=diagnostics, inner_splits=inner_splits, allocation_replay=replays,
                ridge_tuning={b:{k: (loss/len(source)).tolist() for k,loss in row.items()}
                              for b,row in ridge_loss.items()},
                source_fit_seconds=time.monotonic()-t0)
    return outer, moments, ridge_loss, diag


class QueryPanel:
    """Return target outcomes only at explicitly purchased item IDs."""
    def __init__(self, complete):
        self.__complete = complete
        self.rows, self.n = complete.shape

    def __call__(self, ids, b):
        ids = np.asarray(ids)
        if ids.ndim not in (1, 2) or ids.shape[-1] != b or ids.min() < 0 or ids.max() >= self.n:
            raise ValueError('invalid query shape, budget, or item')
        if np.any(np.diff(np.sort(ids, axis=-1), axis=-1) == 0):
            raise ValueError('duplicate query')
        if ids.ndim == 1:
            return self.__complete[:, ids]
        if len(ids) != self.rows:
            raise ValueError('wrong number of row-specific query sets')
        return np.take_along_axis(self.__complete, ids, axis=1)


def audit_on(query, core, core_y, p, u_sum, bins, count, permutations, n, multiplier):
    ids = np.concatenate([u[:a] for u, a in zip(permutations, count)])
    items = np.r_[core, ids]
    obs = query(items, len(items))
    y = obs[:, len(core):]
    p_a = p[:, ids]
    sizes = np.array([len(u) for u in bins])
    prediction = estimate(core_y, u_sum, y, p_a, sizes, count, multiplier, n)
    return prediction, items, obs


def predict_budget(query, source, model, moments, rl, tuned, b, draws, key, draw_key, *, full_controls=True):
    """No reference totals or full target rows are put in this function's scope."""
    n, m, c = query.n, query.rows, b//3
    h = h_fine(b)
    diff = source.mean(axis=0)
    var, bias, pen = (tuned[k] for k in ('item_variance', 'bias_mae_half_items', 'ability_penalty'))
    w_a, w_r = gp_weight(var, bias, b), gp_weight(var, bias, b, cluster=False)
    ia, weights, deg_irt = anchors(model.features(), b, seed('irt-anchors', *key, 'outer', b))
    core, core_weights, deg_core = anchors(model.features(), c, seed('irt-core', *key, 'outer', b))
    ka, k_weights, deg_correct = anchors(source.T, b, seed('correct-anchors', *key, 'outer', b))
    forward = forward_items(source, b)
    obs = query(ia, b)
    anchor_raw = obs @ weights
    anchor_irt = pirt(model, ia, obs, pen)
    preds = {'correct_anchor': (query(ka, b) @ k_weights)[None, :], 'irt_anchor': anchor_raw[None, :],
             'pirt_anchor': anchor_irt[None, :], 'gpirt_anchor': (w_a*anchor_raw+(1-w_a)*anchor_irt)[None, :]}
    ids = {'correct_anchor': ka, 'irt_anchor': ia, 'ridge_forward': forward, 'core_only': core}
    for name, its in [('ridge_anchor', ia), ('ridge_forward', forward)]:
        alpha = RIDGE_PEN[np.argmin(rl[name])]
        offset, beta = ridge_fit(source, its, [alpha])
        preds[name] = (query(its, b) @ beta + offset).T
    cy = query(core, c)
    ability = target_ability(model, core, cy, pen)
    core_p = model.probabilities(ability)
    u_sum = core_p.sum(axis=1) - core_p[:, core].sum(axis=1)
    preds['core_only'] = ((cy.sum(axis=1) + u_sum)/n)[None, :]

    empty = np.array([], dtype=int)
    fine = strata(diff, core, h)
    sizes = np.array([len(u) for u in fine])
    li, counts, obj = learn_design(sizes, b-c, n, moments[h])
    lam = POWERS[li]
    raw_bins = strata(diff, empty, h)
    raw_sizes = np.array([len(u) for u in raw_bins])
    raw_counts = allocate(raw_sizes, b, np.ones(h))
    designs = {'audit_'+k: (fine, a, lam) for k,a in counts.items()}
    designs.update(audit_lambda0=(fine, counts['joint'], 0.), audit_lambda1=(fine, counts['joint'], 1.),
                   audit_independent=(fine, counts['joint'], lam))
    if b in (16, 32) and full_controls:
        h2 = h_coarse(b)
        coarse = strata(diff, core, h2)
        cs = np.array([len(u) for u in coarse])
        _, coarse_counts, _ = learn_design(cs, b-c, n, moments[h2], li)
        designs.update({'audit_coarse_'+k: (coarse, a, lam) for k,a in coarse_counts.items()})
    if b == 32 and full_controls:
        designs['audit_core_prop_lambda1'] = (fine, counts['prop'], 1.)
    new_methods = ['srs', 'stratified', 'pirt_srs', 'gpirt_srs', 'pirt_same_items', *designs]
    if b == 32 and full_controls:
        new_methods.append('audit_nocore_source_mean')
    by_draw = {k: [] for k in new_methods}
    item_draws = {k: [] for k in ('srs', 'stratified', 'audit_joint', 'audit_score', 'audit_prop', 'audit_independent')}
    item_draws.update({k: [] for k in designs if k.startswith('audit_coarse')})
    t_audit, t_srs = [], []
    answer_audit, answer_srs = [], []
    for draw in range(draws):
        gen = rng('srs', *draw_key, b, draw)
        si = gen.choice(n, b, replace=False)
        sy = query(si, b)
        by_draw['srs'].append(sy.mean(axis=1))
        item_draws['srs'].append(si)
        t_srs.append(target_ability(model, si, sy, pen))
        answer_srs.append(sy.sum(axis=1))
        for name, (bins, count, power) in designs.items():
            sizes_i = np.array([len(u) for u in bins])
            if name == 'audit_independent':
                row_ids = independent_sample(bins, count, m, rng('independent', *draw_key, b, draw))
                row_items = np.concatenate([np.broadcast_to(core, (m, c)), row_ids], axis=1)
                obs_i = query(row_items, b)
                p_i = np.take_along_axis(core_p, row_ids, axis=1)
                pred = estimate(cy, u_sum, obs_i[:, c:], p_i, sizes_i, count, power, n)
                by_draw[name].append(pred)
                item_draws[name].append(row_items)
            else:
                # Same permutation for fine designs with different counts; coarser strata separately coupled.
                g = rng('audit-strata', *draw_key, b, draw, len(bins))
                permutations = [g.permutation(u) for u in bins]
                pred, item_ids, obs_i = audit_on(query, core, cy, core_p, u_sum, bins, count, permutations, n, power)
                by_draw[name].append(pred)
                if name in item_draws:
                    item_draws[name].append(item_ids)
                if name == 'audit_joint':
                    t_audit.append(target_ability(model, item_ids, obs_i, pen))
                    answer_audit.append(obs_i.sum(axis=1))
        g = rng('raw-strata', *draw_key, b, draw)
        ix = np.concatenate([g.permutation(u)[:a] for u,a in zip(raw_bins, raw_counts)])
        ans = query(ix, b)
        no_p = np.zeros((m, b))
        by_draw['stratified'].append(estimate(cy[:, :0], 0., ans, no_p, raw_sizes, raw_counts, 0., n))
        item_draws['stratified'].append(ix)
        if 'audit_nocore_source_mean' in by_draw:
            by_draw['audit_nocore_source_mean'].append(estimate(cy[:, :0], diff.sum(), ans, diff[ix],
                                                                 raw_sizes, raw_counts, 1., n))
    for origin, t, obs_sum, out in [('audit_joint', t_audit, answer_audit, 'pirt_same_items'),
                                    ('srs', t_srs, answer_srs, 'pirt_srs')]:
        a = np.array(t)
        p_all = model.totals(a.reshape(-1, a.shape[-1])).reshape(draws, m)
        p_obs = np.array([model.probabilities(tt, items).sum(axis=1) for tt,items in zip(a, item_draws[origin])])
        by_draw[out] = (p_all - p_obs + obs_sum) / n
    by_draw['gpirt_srs'] = w_r*np.asarray(by_draw['srs']) + (1-w_r)*np.asarray(by_draw['pirt_srs'])
    preds.update({k: np.asarray(v) for k,v in by_draw.items()})
    ids.update({k: np.asarray(v) for k,v in item_draws.items()})
    for name, p in preds.items():
        if p.shape not in ((1, m), (draws, m)) or not np.isfinite(p).all():
            raise ValueError(f'invalid predictions for {name}: {p.shape}')
    if 'audit_nocore_source_mean' in preds:
        shift = preds['audit_nocore_source_mean']-preds['stratified']
        if np.max(np.ptp(shift, axis=1)) > 1.e-12:
            raise AssertionError('common no-core predictor must preserve each shared gap')
    # Query IDs are emitted once per identical design; fixed weights recorded separately.
    aliases = dict(pirt_anchor='irt_anchor', gpirt_anchor='irt_anchor', ridge_anchor='irt_anchor',
                   pirt_srs='srs', gpirt_srs='srs', pirt_same_items='audit_joint',
                   audit_lambda0='audit_joint', audit_lambda1='audit_joint',
                   audit_core_prop_lambda1='audit_prop', audit_nocore_source_mean='stratified')
    diag = dict(budget=b, draws=draws, core_size=c, strata_sizes=sizes.tolist(), raw_strata_sizes=raw_sizes.tolist(),
                raw_strata_counts=raw_counts.tolist(), powers=POWERS.tolist(), power=float(lam),
                power_estimated_objective=obj, gp_irt_anchor_weight=w_a, gp_irt_srs_weight=w_r,
                audit_designs={k: dict(h=len(g), sizes=[len(u) for u in g], counts=a.tolist(), power=float(w),
                                       free_slots=int(a.sum()-sum(min(2,len(u)) for u in g)))
                               for k,(g,a,w) in designs.items()},
                item_aliases={k:v for k,v in aliases.items() if k in preds},
                anchor_degenerate_splitoff={'irt': int(deg_irt), 'correct': int(deg_correct), 'core': int(deg_core)},
                ridge_penalties={k: float(RIDGE_PEN[np.argmin(v)]) for k,v in rl.items()},
                source_moments={k: v.tolist() for k,v in moments.items()})
    ids.update(irt_weights=weights, correctness_weights=k_weights, core_weights=core_weights)
    ids.update({f'fine_stratum{i}': u for i,u in enumerate(fine)})
    ids.update({f'raw_stratum{i}': u for i,u in enumerate(raw_bins)})
    if 'audit_coarse_joint' in designs:
        ids.update({f'coarse_stratum{i}': u for i,u in enumerate(designs['audit_coarse_joint'][0])})
    return preds, ids, diag, (core_p, designs)


def score_mechanism(complete, preds, parts):
    """Only post-prediction: exact break-even diagnostics at the fixed core."""
    p, designs = parts
    totals = complete.sum(axis=1).astype(np.int64)
    ref = totals / complete.shape[1]
    ii, jj, _, ties, _ = pair_indices(totals, complete.shape[1])
    score_bias = preds['core_only'][0]-ref
    out = dict(row_score_bias=score_bias, pair_i=ii, pair_j=jj, pair_gap_bias=score_bias[ii]-score_bias[jj],
               pair_true_gap=ref[ii]-ref[jj], panel_exact_truth_ties=np.array(ties))
    for name, (bins, count, power) in designs.items():
        v, gap, independent, cov = analytic_variances(complete, p, bins, count, power, ii, jj)
        for suffix, x in [('score_variance', v), ('gap_variance', gap),
                          ('gap_independent_variance', independent), ('gap_covariance', cov)]:
            out[name+'__'+suffix] = x
    return out, totals


def save_npz(path, values):
    temp = path.with_suffix('.tmp.npz')
    np.savez_compressed(temp, **values)
    temp.replace(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--raw', default='data/raw')
    ap.add_argument('--design', default='work/design/inventory.json')
    ap.add_argument('--out', default='work/cases')
    ap.add_argument('--benchmark', required=True, choices=OPEN+HELM)
    ap.add_argument('--regime', required=True,
                    choices=['publisher','name_random','row_random','lineage','sibling_absent','sibling_present'])
    ap.add_argument('--fold', type=int, choices=range(5))
    ap.add_argument('--budget', type=int, choices=BUDGETS, help='run only one budget (e.g., solver-sensitivity rerun)')
    ap.add_argument('--irt-steps', type=int, default=240, help='source L-BFGS iteration ceiling; 240 for locked study')
    ap.add_argument('--draws', type=int, default=32, help='secondary joint draws')
    ap.add_argument('--primary-draws', type=int, default=256, help='generate fixed prefix for 32/64/128/256 precision rule')
    ap.add_argument('--skip-verify', action='store_true', help='only if the upstream data lock already verified the hashes')
    args = ap.parse_args()
    single_thread()
    if not args.skip_verify:
        verify_or_fetch(args.raw)
    inventory = json.loads(Path(args.design).read_text())
    bm, regime = args.benchmark, args.regime
    full = load_scores(args.raw, bm)
    bset = BUDGETS if regime in ('publisher','name_random','row_random') else (32,)
    if args.budget is not None:
        if args.budget not in bset:
            ap.error('budget not available for this regime')
        bset = (args.budget,)
    for f, src, tgt in panels(inventory, bm, regime):
        if args.fold is not None and args.fold != f:
            continue
        folder = Path(args.out) / regime / bm / f'fold{f}'
        folder.mkdir(parents=True, exist_ok=True)
        if (folder / 'fit.json').exists():
            raise ValueError(f'will not overwrite completed panel: {folder}')
        t0 = time.monotonic()
        source = full[src]
        groups = inner_groups(inventory[bm]['rows'], src, regime)
        split_key = ('sibling' if regime.startswith('sibling') else regime, bm, f)
        model, moments, rl, tune = train_design(source, groups, src, bset, split_key, irt_steps=args.irt_steps)
        print(f'Trained {regime}/{bm}/{f}: {tune["source_fit_seconds"]:.2f}s, dim {tune["dim"]}', flush=True)
        q = QueryPanel(full[tgt])
        for b in bset:
            t1 = time.monotonic()
            draws = args.primary_draws if (b, regime) == (32, 'publisher') else args.draws
            p, ids, d, parts = predict_budget(q, source, model, moments[b], rl[b], tune, b, draws, split_key, split_key)
            # Check leakage by complement poisoning for every deterministic and stochastic
            # method on benchmark-sized synthetic cases in tests; actual target scoring below.
            save_npz(folder / f'b{b}_predictions.npz', p)
            save_npz(folder / f'b{b}_queries.npz', {k: v.astype(np.uint16) if not k.endswith('weights') else v for k,v in ids.items()})
            mechanism, truth = score_mechanism(full[tgt], p, parts)
            save_npz(folder / f'b{b}_mechanism.npz', mechanism)
            d.update(predict_score_seconds=time.monotonic()-t1)
            (folder / f'b{b}_design.json').write_text(json.dumps(d, indent=2, allow_nan=False)+'\n')
        save_npz(folder / 'membership_truth.npz', dict(source_rows=src, target_rows=tgt, target_totals=truth,
                                                       n_items=np.array(full.shape[1])))
        tune.update(panel_run_seconds=time.monotonic()-t0)
        (folder / 'fit.json').write_text(json.dumps(tune, indent=2, allow_nan=False)+'\n')
        print(f'Finished {regime}/{bm}/{f} in {tune["panel_run_seconds"]:.2f}s', flush=True)


if __name__ == '__main__':
    main()
