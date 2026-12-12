"""Census, response/roster variants, and paired task-menu perturbations."""
import argparse
import json
from pathlib import Path
import time
import resource

import numpy as np
import pandas as pd

from .sources import ROOT, CACHE, load
from .panels import order_audit
from .solve import RULES, score, caps, solve, rivals, minimum_cap, minimum_tasks

MARGIN = .10
ABS_CAPS = (1, 2, 5, 10, 20, 100)
HEAD_CAPS = (5, 10, 20, 40, 100)
PRIMARY_CAP = 10
FRONT_GAP = 5.
SEED = 460521
REPS = 600
HELM_SUBJECTS = 45


def field(values):
    return [float(x) if np.isfinite(x) else None for x in values]


def prepare(board, margin):
    x = board.x
    pre = np.stack([score(x, rule) for rule in RULES])
    thresholds = [rivals(s, board.ids) for s in pre]
    h = np.stack([z[0] for z in thresholds])
    r = np.stack([z[1] for z in thresholds])
    rank = np.stack([1 + np.searchsorted(np.sort(-s), -s, side='left') for s in pre])
    gap = np.maximum(0, h + margin - pre)
    common = np.all(h - pre >= -1e-9, axis=0)  # no sole rule leader included
    front = board.native >= board.native.max() - FRONT_GAP - 1e-9
    return pre, h, r, rank, gap, common, front


def case(board, scenario, margin, family, cap_values, *, matched=False, witnesses=None):
    x, ids = board.x, board.ids
    pre, h, r, rank, gap, common, front = prepare(board, margin)
    target_scores = h + margin
    md = []
    for k, rule in enumerate(RULES):
        min_cap = minimum_cap(x, target_scores[k], rule, family)
        for c in cap_values:
            u = caps(x, family, c)
            best, control, y = solve(x, u, target_scores[k], rule, full=True)
            top = score(u, rule)
            assert np.all(np.isfinite(best) == (min_cap <= c + 1e-8))
            lift = np.full(len(x), np.nan)
            if matched:
                lift = solve(x, u, pre[k] + gap[0], rule)
                if rule == 'mean':
                    assert np.allclose(lift, best)
            sparse = minimum_tasks(x, u, target_scores[k], rule)
            assert np.array_equal(np.isfinite(sparse), np.isfinite(best))
            md.append(pd.DataFrame(dict(board=board.name, scenario=scenario, target=ids,
                                        tasks=x.shape[1], native_mean=board.native, front=front,
                                        common=common, rule=rule, margin=margin, family=family,
                                        cap=c, before=pre[k], best_rival=h[k], rival=r[k], rank=rank[k],
                                        hurdle=gap[k], end=top, min_cap=min_cap, cost=best,
                                        equal_cost=control, matched_cost=lift, min_tasks=sparse)))
            if witnesses is not None and scenario == 'primary' and c == PRIMARY_CAP:
                for i in np.flatnonzero(front):
                    witnesses.append(dict(board=board.name, target=str(ids[i]), rule=rule,
                                          cap=c, margin=margin, rival=str(r[k, i]),
                                          threshold=float(target_scores[k, i]),
                                          tasks=list(board.tasks), before=field(x[i]), upper=field(u[i]),
                                          after=field(y[i])))
    return md


def open_rosters(open_b):
    avail = open_b.available & ~open_b.flagged
    yield open_b.select(name='open_available', rows=avail)
    order = np.lexsort((open_b.ids, -open_b.native))
    seen, keep = set(), []
    for i in order:
        f = open_b.fullname[i]
        if f not in seen and not open_b.flagged[i]:
            seen.add(f)
            keep.append(i)
    yield open_b.select(name='open_one_name', rows=sorted(keep))


def menus(helm, open_b):
    rng = np.random.default_rng(SEED)
    for i in range(REPS):
        s = rng.integers(0, len(helm.tasks), len(helm.tasks))
        yield helm, 'helm_boot', i, s
    for i in range(REPS):
        s = np.sort(rng.choice(len(helm.tasks), size=HELM_SUBJECTS, replace=False))
        yield helm, 'helm_sub', i, s
    for i in range(len(open_b.tasks)):
        ix = [j for j in range(len(open_b.tasks)) if j != i]
        yield open_b, 'open_drop', i, ix


def perturbed(helm, open_b, task_path):
    dims = {b.name: prepare(b, MARGIN)[-2:] for b in (helm, open_b)}
    rows = []
    with task_path.open('w') as f:
        for full, scenario, rep, cols in menus(helm, open_b):
            b = full.select(cols=cols)
            record = dict(board=full.name, scenario=scenario, replicate=rep,
                          tasks=[full.tasks[j] for j in cols])
            f.write(json.dumps(record) + '\n')
            c_ref, f_ref = dims[full.name]
            # All entrants remain eligible and both rival thresholds and caps
            # are recomputed. Cohort labels only are frozen from full tasks.
            pre, h, r, _, gap, _, _ = prepare(b, MARGIN)
            for k, rule in enumerate(RULES):
                t = h[k] + MARGIN
                min_c = minimum_cap(b.x, t, rule, 'absolute')
                for c in (PRIMARY_CAP, 100):
                    u = caps(b.x, 'absolute', c)
                    cost = solve(b.x, u, t, rule)
                    assert np.all(np.isfinite(cost) == (min_c <= c + 1e-8))
                    rows.append(pd.DataFrame(dict(board=b.name, scenario=scenario, replicate=rep,
                                                  target=b.ids, tasks=b.x.shape[1], front=f_ref,
                                                  common=c_ref, rule=rule, cap=c, before=pre[k],
                                                  best_rival=h[k], rival=r[k], hurdle=gap[k],
                                                  min_cap=min_c, cost=cost)))
    return pd.concat(rows, ignore_index=True)


def write_frame(df, p):
    df.to_parquet(p, index=False, compression='zstd')


def main(out, cache, menu_only=False, census_only=False):
    start = time.perf_counter()
    out.mkdir(exist_ok=True, parents=True)
    helm, op, raw = load(cache)
    if not menu_only:
        md = []
        ws = []
        roster_b = list(open_rosters(op))
        for b in (helm, op):
            md += case(b, 'primary', MARGIN, 'absolute', ABS_CAPS, matched=True, witnesses=ws)
            md += case(b, 'headroom', MARGIN, 'headroom', HEAD_CAPS, matched=True)
            for e in (.01, .50):
                md += case(b, 'margin', e, 'absolute', (PRIMARY_CAP, 100))
        for b in [raw, *roster_b]:
            md += case(b, 'input', MARGIN, 'absolute', ABS_CAPS, matched=True)
        write_frame(pd.concat(md, ignore_index=True), out / 'cases.parquet')
        with (out/'witnesses.jsonl').open('w') as f:
            for row in ws:
                f.write(json.dumps(row, ensure_ascii=False) + '\n')
        info = {'margin': MARGIN, 'absolute_caps': ABS_CAPS, 'headroom_caps_pct': HEAD_CAPS,
                'front_within_native_pp': FRONT_GAP, 'primary_cap': PRIMARY_CAP,
                'helm_replicates': REPS, 'helm_subsample_size': HELM_SUBJECTS, 'seed': SEED, 'boards': {}}
        for b in [helm, op, raw, *roster_b]:
            base, _, _, _, _, common, front = prepare(b, MARGIN)
            info['boards'][b.name] = dict(n=len(b.ids), tasks=b.tasks, all_front=int(front.sum()),
                                          top_native=float(b.native.max()),
                                          common_front=int((common & front).sum()),
                                          common_all=int(common.sum()),
                                          leaders={r: list(b.ids[abs(base[k]-base[k].max()) < 1e-9])
                                                   for k, r in enumerate(RULES)})
        (out/'design.json').write_text(json.dumps(info, indent=2, ensure_ascii=False)+'\n')
        (out/'metric_panel_order.json').write_text(json.dumps(order_audit(op, raw), indent=2)+'\n')
        print('census generated', flush=True)
    if not census_only:
        reps = perturbed(helm, op, out/'task_menus.jsonl')
        write_frame(reps, out/'perturb.parquet')
        print(f'{len(reps)} perturbation cases generated', flush=True)
    r = resource.getrusage(resource.RUSAGE_SELF)
    print(f'run wall {time.perf_counter()-start:.2f} s; CPU {r.ru_utime+r.ru_stime:.2f} s; peak RSS {r.ru_maxrss/1024:.1f} MiB')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, default=ROOT/'results')
    p.add_argument('--cache', type=Path, default=CACHE)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--menu-only', action='store_true')
    mode.add_argument('--census-only', action='store_true')
    a = p.parse_args()
    main(a.out, a.cache, a.menu_only, a.census_only)
