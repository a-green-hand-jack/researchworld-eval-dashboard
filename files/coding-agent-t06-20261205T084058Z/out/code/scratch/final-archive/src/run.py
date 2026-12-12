"""Run the fixed-design experiment and export both trial and summary records."""
import argparse
import csv
import json
import resource
import time
from pathlib import Path

import numpy as np
from scipy.stats import beta

from acquire import check
from datasets import load
from model import BT, TOL, budget, paired_boot, stress_trace, targets

FRACS = (.001, .005, .01, .02, .05)
RANDOM_REPS = 2000
BOOT_REPS = 2000
PANEL_REPS = 128


def write_csv(path, rows):
    assert rows
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def cp(x, n):
    return (beta.ppf(.025, x, n + 1 - x) if x else 0.,
            beta.ppf(.975, x + 1, n - x) if x < n else 1.)


def pair_audit(bt, frac_list, refine=True):
    ds = bt.p.key
    n, e = len(bt.p.y), len(bt.e)
    bs = [budget(f, n, e) for f in frac_list]
    contrasts, levels = [], []
    for (a, b), (leader, adj) in targets(bt).items():
        c = bt.contrast(a, b)
        gap = c @ bt.theta
        se = np.sqrt(c @ bt.inv @ c)
        assert gap > TOL, (ds, 'clean order tied', a, b, gap)
        full, prefix = bt.target(a, b)
        diagonal, _ = bt.target(a, b, diagonal=True)
        max_cert = bt.certain_budget(prefix, gap, se)
        upper = None
        best_method = ''
        equiv = np.count_nonzero(bt.p.eligible & ((bt.p.a == a) | (bt.p.a == b) |
                                                   (bt.p.b == a) | (bt.p.b == b)))
        base = dict(dataset=ds, ridge=bt.ridge, a=bt.p.models[a], b=bt.p.models[b],
                    leader=int(leader), adjacent=int(adj), n_rows=n, n_eligible=e,
                    eligible_touching=equiv, clean_gap=gap, contrast_norm=se)
        for f, k in zip(frac_list, bs):
            # All candidates select distinct eligible rows with positive directional score.
            mf = c @ bt.flipped(full[:k]); md = c @ bt.flipped(diagonal[:k])
            lin = prefix[min(k, len(prefix) - 1)]
            remainder = bt.error_radius(k) * se
            lb = gap - (lin + remainder)
            assert lb <= min(mf, md) + TOL
            assert (lb > TOL) == (max_cert >= k)
            levels.append(dict(**base, fraction=f, k=k, linear_loss=lin, remainder=remainder,
                               margin_lower=lb, margin_full=mf, margin_diag=md,
                               edits_full=len(full[:k]), edits_diag=len(diagonal[:k]),
                               cert=int(lb > TOL), full_witness=int(mf < -TOL),
                               diag_witness=int(md < -TOL),
                               full_nonincident=int(np.count_nonzero(~np.isin(bt.p.a[full[:k]], [a, b]) &
                                                                   ~np.isin(bt.p.b[full[:k]], [a, b])))))
            for method, m, ids in [('full', mf, full), ('diag', md, diagonal)]:
                if m >= -TOL:
                    continue
                hi = len(ids[:k])
                if upper is not None and hi >= upper:
                    continue
                if refine:
                    lo = max_cert
                    # Each hi is verified. We do not assume strict monotonicity of refits.
                    while hi - lo > 1:
                        j = (hi + lo) // 2
                        if c @ bt.flipped(ids[:j]) < -TOL:
                            hi = j
                        else:
                            lo = j
                upper, best_method = hi, method
        assert upper is None or upper > max_cert
        contrasts.append(dict(**base, cert_max=max_cert, witness=upper, witness_method=best_method))
    return contrasts, levels


def dataset_row(b):
    p = b.p
    expo = np.bincount(np.r_[p.a, p.b], minlength=len(p.models))
    links = np.unique(np.sort(np.c_[p.a, p.b], axis=1), axis=0)
    n = len(p.y)
    return dict(dataset=p.key, ridge=b.ridge, n_rows=n, n_models=len(p.models), n_pairs=len(links),
                n_design=b.m, n_eligible=len(b.e), n_ties=int(np.sum(p.y == .5)),
                min_exposure=min(expo), median_exposure=float(np.median(expo)), max_exposure=max(expo),
                leverage_max=b.L, home_effect=(b.theta[-1] if p.home else None),
                leader=p.models[b.order[0]], runnerup=p.models[b.order[1]],
                leader_gap=b.theta[b.order[0]] - b.theta[b.order[1]])


def run(args):
    start = time.perf_counter()
    timings = {}
    def mark(key, t):
        timings[key] = round(time.perf_counter() - t, 3)

    args.out.mkdir(parents=True, exist_ok=True)
    check(args.data)
    panels, cells, meta, alts = load(args.data)
    mark('verify_and_load', start)
    datasets, scores, contrasts, levels = [], [], [], []
    prim = []
    for p, l in [(p, 1.) for p in panels + alts] + [(p, .1) for p in panels]:
        t = time.perf_counter()
        b = BT(p, l)
        if p.key in {x.key for x in panels} and l == 1.:
            prim.append(b)
        datasets.append(dataset_row(b))
        for rank, j in enumerate(b.order, 1):
            scores.append(dict(dataset=p.key, ridge=l, rank=rank, entity=p.models[j], score=b.theta[j]))
        cc, ll = pair_audit(b, FRACS)
        contrasts.extend(cc); levels.extend(ll)
        mark(f'audit_{p.key}_{l}', t)
    write_csv(args.out / 'datasets.csv', datasets)
    write_csv(args.out / 'scores.csv', scores)
    write_csv(args.out / 'brackets.csv', contrasts)
    write_csv(args.out / 'audit.csv', levels)
    summary, trial_rows = [], []
    for tag, batch in enumerate(([prim[0]], prim[1:3], [prim[3]])):
        t = time.perf_counter()
        batch_e = batch[0].e
        n = len(batch[0].p.y)
        for i, f in enumerate(FRACS):
            k = budget(f, n, len(batch_e))
            rng = np.random.default_rng(np.random.SeedSequence([490171, tag, i]))
            samples = np.array([rng.choice(batch_e, size=k, replace=False) for _ in range(args.reps)])
            assert (k == 0 or np.all(np.diff(np.sort(samples, axis=1), axis=1) != 0))
            for bt in batch:
                assert len(bt.p.y) == n and np.array_equal(bt.e, batch_e)
                pid = bt.p.key
                r = stress_trace(bt, samples)
                for j, (top, adj, nonstrict, strict) in enumerate(r):
                    trial_rows.append(dict(dataset=pid, fraction=f, trial=j, k=k, top_gap=top,
                                           min_adj=adj, nonstrict=int(nonstrict), strict=int(strict)))
                for endpoint, hits in [('leader', r[:, 0] <= TOL), ('order', r[:, 1] <= TOL)]:
                    x = np.count_nonzero(hits)
                    lo, hi = cp(x, args.reps)
                    n_pairs = len(bt.order) * (len(bt.order) - 1) // 2
                    summary.append(dict(dataset=pid, fraction=f, k=k, n_rows=n, n_eligible=len(batch_e),
                                        realized_share_fit=k/n, realized_share_eligible=k/len(batch_e),
                                        endpoint=endpoint, n_reps=args.reps, n_events=x,
                                        probability=x/args.reps, lo=lo, hi=hi,
                                        mean_inversion=r[:, 3].mean()/n_pairs,
                                        n_pairs=n_pairs))
        mark(f'random_{batch[0].p.key}', t)
    write_csv(args.out / 'random_trials.csv', trial_rows)
    write_csv(args.out / 'random_summary.csv', summary)

    t = time.perf_counter()
    h, g = prim[1:3]
    boots = paired_boot(h, g, args.boot, np.random.default_rng(720143))
    index = h.p.models.index
    alpha, bravo = index('gpt-4'), index('claude-v1')
    write_csv(args.out / 'question_bootstrap.csv', [dict(
        trial=i, human_gap=r[0, alpha] - r[0, bravo], gpt_gap=r[1, alpha] - r[1, bravo],
        diff_gap=r[2, alpha] - r[2, bravo],
        human_winner=h.p.models[r[0].argmax()], gpt_winner=g.p.models[r[1].argmax()])
        for i, r in enumerate(boots)])
    mark('question_bootstrap', t)

    t = time.perf_counter()
    rng = np.random.default_rng(27182)
    reroll = []
    for rep in range(args.panels):
        hh, gg = (BT(p) for p in cells.draw(rng))
        for b in (hh, gg):
            k = budget(.01, len(b.p.y), len(b.e))
            _, lvl = pair_audit(b, (.01,), refine=False)
            lead = [r for r in lvl if r['leader']]
            reroll.append(dict(trial=rep, dataset=b.p.key, n_rows=len(b.p.y), n_eligible=len(b.e), k=k,
                               winner=b.p.models[b.order[0]],
                               gap=b.theta[alpha] - b.theta[bravo],
                               all_cert=int(all(r['cert'] for r in lead)),
                               any_witness=int(any(r['full_witness'] or r['diag_witness'] for r in lead))))
    write_csv(args.out / 'human_panel_redraws.csv', reroll)
    mark('human_panel_redraws', t)
    meta['mt']['questions'] = len(set(q for q, *_ in cells.keys))
    meta['mt']['label_agree'] = int(np.count_nonzero(h.p.y == g.p.y))
    (args.out / 'data_flow.json').write_text(json.dumps(meta, indent=2) + '\n')
    timing = dict(elapsed_s=round(time.perf_counter() - start, 3), work_s=timings,
                  cpu_user_s=resource.getrusage(resource.RUSAGE_SELF).ru_utime,
                  cpu_system_s=resource.getrusage(resource.RUSAGE_SELF).ru_stime,
                  maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  reps_random=args.reps, reps_boot=args.boot, reps_panel_redraw=args.panels)
    (args.out / 'resources.json').write_text(json.dumps(timing, indent=2) + '\n')
    print(json.dumps(timing, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=Path('data'))
    p.add_argument('--out', type=Path, default=Path('results'))
    p.add_argument('--smoke', action='store_true')
    a = p.parse_args()
    a.reps, a.boot, a.panels = (5, 5, 3) if a.smoke else (RANDOM_REPS, BOOT_REPS, PANEL_REPS)
    run(a)
