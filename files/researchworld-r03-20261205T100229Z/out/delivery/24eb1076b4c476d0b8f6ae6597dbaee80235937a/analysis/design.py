"""Freeze task banks/cohorts using only suite metadata and historical reference masks."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd


OUTER_SEEDS = [518211, 724693, 930547]
RANDOM_SEEDS = list(range(1001, 1065))
BOOT_SEED = 810327
REFERENCE_SALT = 'reference-historical-v1:'
PRIMARY_WIDTHS = [16, 12, 8, 5, 4]
PRIMARY_GRID = [0, 1, 2, 3, 5, 8, 12, 16]


def hash_order(x, salt):
    return hashlib.sha256(f'{salt}{x}'.encode()).hexdigest()


def choose_bank(mask, group, types, width, rotation, reuse, support_floor):
    """Rotate through task types, maximize complete groups/rows, diversify banks.

    Within a type consider the candidates retaining >=90% of the best possible
    group count (rounded up). Prefer least-used across earlier rotations within
    that tier, then more groups, more rows, and SHA-256 tie break.
    """
    # Types with no task meeting the reference group floor remain targets only.
    pool = [j for j in range(mask.shape[1]) if len(set(group[mask[:,j]])) >= support_floor]
    if len(pool) < width:
        return []
    categories = sorted({types[j] for j in pool})
    categories = categories[rotation % len(categories):] + categories[:rotation % len(categories)]
    bank, keep = [], np.ones(len(mask), bool)
    for step in range(width):
        cat = categories[step % len(categories)]
        options = [j for j in pool if j not in bank and types[j] == cat]
        if not options:
            options = [j for j in pool if j not in bank]
        scores = {j: (len(np.unique(group[keep & mask[:,j]])), int(np.sum(keep & mask[:,j]))) for j in options}
        top = max(x[0] for x in scores.values())
        options = [j for j in options if 10*scores[j][0] >= 9*top]
        j = min(options, key=lambda i: (reuse[i], -scores[i][0], -scores[i][1], hash_order(i, f'bank{rotation}:')))
        bank.append(j)
        keep &= mask[:,j]
    return sorted(bank)


def audit_eligible(mask, bank, targets):
    return mask[:, bank].all(1) & mask[:, targets].any(1)


def prep(ds, source, out):
    y = pd.read_parquet(source/'scores.parquet')
    rows = pd.read_parquet(source/'models.parquet').loc[y.index]
    tasks = pd.read_parquet(source/'tasks.parquet').loc[y.columns]
    observed = y.notna().to_numpy()
    names = list(y.columns)
    if ds == 'mteb':
        group = rows.group_link.to_numpy()
        groups = sorted(set(group), key=lambda g: hash_order(g, REFERENCE_SALT))
        ref = np.isin(group, groups[:max(1, len(groups)//4)])
        trials = []
        single_floor_g = max(12, int(np.ceil(.45*len(set(group[ref])))))
        keep_floor_g = max(12, int(np.ceil(len(set(group[ref]))/3)))
        for width in PRIMARY_WIDTHS:
            reuse = Counter()
            banks = []
            counts = []
            for r in range(3):
                b = choose_bank(observed[ref], group[ref], tasks.type.to_numpy(), width, r, reuse, single_floor_g)
                t = sorted(set(range(len(tasks))) - set(b))
                keep = audit_eligible(observed[ref], b, t) if b else np.zeros(ref.sum(), bool)
                counts.append(dict(rows=int(keep.sum()), groups=len(set(group[ref][keep]))))
                reuse.update(b)
                banks.append(b)
            trials.append(dict(width=width, marginal_group_floor=single_floor_g, group_floor=keep_floor_g, row_floor=20, counts=counts))
            if all(c['groups'] >= keep_floor_g and c['rows'] >= 20 for c in counts):
                break
        else:
            raise ValueError(f'No reference-supported MTEB query bank: {trials}')
        budgets = sorted(set([i for i in PRIMARY_GRID if i <= width] + [width]))
        attempts = [i for i in PRIMARY_GRID if i <= len(tasks)-1]
    else:
        group = rows.group_link.to_numpy()
        ref = np.zeros(len(group), bool)
        # Six symmetric four-probe banks, reserving each task twice as target.
        banks = [sorted(set(range(6)) - {r, (r+1)%6}) for r in range(6)]
        trials = []
        budgets = list(range(5))
        attempts = list(range(6))
    episodes, qa = [], []
    eligibility = []
    for i,b in enumerate(banks):
        t = sorted(set(range(len(tasks))) - set(b))
        elig = audit_eligible(observed, b, t)
        mask = elig & ~ref
        eligibility.append(mask)
        match = mask & rows.groupby('group_link')['alias'].transform('size').gt(1).to_numpy()
        episodes.append(dict(id=f'a{i}', bank=[names[j] for j in b], target=[names[j] for j in t], budgets=budgets))
        qa.append(dict(episode=f'a{i}', bank_n=len(b), target_n=len(t), bank_types=dict(Counter(tasks.type.iloc[b])),
                       exactly_k_eligible_rows=int(mask.sum()), groups_link=len(set(rows.group_link[mask])),
                       groups_proxy=len(set(rows.group_proxy[mask])), rows_with_possible_group_match=int(match.sum()),
                       matching_groups=len(set(rows.group_link[match])),
                       known_target_cells=int(observed[mask][:,t].sum()),
                       observed_target_tasks=int(observed[mask][:,t].any(0).sum()),
                       task_cells={names[j]: int(observed[mask,j].sum()) for j in t},
                       attempt_eligible_rows_if_same_fixed_targets=int(np.sum(~ref & observed[:,t].any(1)))))
    all_eligible = np.stack(eligibility).any(0)
    result = dict(dataset=ds, task_names=names, reference_models=list(y.index[ref]),
                  reference_group_count=len(set(group[ref])), reference_trials=trials,
                  audit=episodes, deployment=dict(id='deploy', bank=names, target=names, budgets=attempts),
                  qa=dict(audit_episodes=qa, unique_audit_models=int(all_eligible.sum()),
                          unique_audit_link_groups=len(set(rows.group_link[all_eligible])),
                          unique_audit_proxy_groups=len(set(rows.group_proxy[all_eligible])),
                          available_deploy_models=int((~ref).sum()), deploy_cells=int(observed[~ref].sum()),
                          deploy_link_groups=len(set(rows.group_link[~ref])),
                          deploy_proxy_groups=len(set(rows.group_proxy[~ref]))))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(ds, json.dumps(result['qa'], sort_keys=True), flush=True)
    return result


def balanced_groups(groups, folds, seed):
    """None of mask, score, task or performance information enters assignment."""
    groups = np.asarray(groups, dtype=str)
    uniq, ic, n = np.unique(groups, return_inverse=True, return_counts=True)
    order = sorted(range(len(uniq)), key=lambda i: (-n[i], hash_order(uniq[i], f'fold{seed}:')))
    loads, counts = np.zeros(folds, int), np.zeros(folds, int)
    assignment = np.empty(len(uniq), dtype=int)
    for i in order:
        f = min(range(folds), key=lambda v: (loads[v], counts[v], v))
        assignment[i] = f
        loads[f] += n[i]
        counts[f] += 1
    return assignment[ic]


def balanced_rows(n, block_labels, seed):
    """Row folds reproduce the exact sizes of the group-blocked folds."""
    labels = np.array(block_labels)
    assert len(labels) == n
    return labels[np.random.default_rng(seed).permutation(n)]


def matched_training(history, additions, mask, seed):
    """For each inserted group sibling, replace one similar outside-group row.

    Match on Hamming distance of entire archived score-availability masks. The
    held-out row's availability is not used. Also return the removed-row IDs.
    """
    if not len(additions):
        return np.asarray(history), np.zeros(0, int)
    rng = np.random.default_rng(seed)
    choices = rng.permutation(history)
    additions = rng.permutation(additions)
    available = np.ones(len(choices), bool)
    removed = []
    for i in additions:
        distances = np.count_nonzero(mask[choices] != mask[i], axis=1)
        distances[~available] = mask.shape[1]+1
        j = np.argmin(distances)
        assert available[j]
        available[j] = False
        removed.append(choices[j])
    return np.sort(np.r_[choices[available], additions]), np.sort(removed)


def outer_splits(rows, ids, groupcol, refs, seed, folds=5):
    g = rows[groupcol].to_numpy()
    folds = min(folds, len(set(g[ids])))
    labels = balanced_groups(g[ids], folds, seed)
    # Proxy splits also withhold any historical design rows that share the
    # test cluster. The predeclared banks remain fixed; proxy sensitivity is
    # descriptive because the reference mask could have shared proxy ancestry.
    for f in range(folds):
        test = ids[labels == f]
        rg = np.unique(g[test])
        hist = np.sort(np.r_[ids[labels != f], refs[~np.isin(g[refs],rg)]])
        assert not set(g[hist]) & set(g[test])
        yield f, hist, test


def halves(test, groups, seed):
    """Two row-disjoint slices within group; the other slice supplies siblings."""
    g = groups[test]
    out = np.full(len(test), -1, int)
    rng = np.random.default_rng(seed)
    for grp in np.unique(g):
        ind = np.flatnonzero(g == grp)
        if len(ind) > 1:
            out[rng.permutation(ind)] = (np.arange(len(ind)) + rng.integers(2)) % 2
    return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--canonical', type=Path, default=Path('data/canonical'))
    p.add_argument('--plans', type=Path, default=Path('data/plans'))
    args = p.parse_args()
    for ds in ['mteb','oll']:
        prep(ds, args.canonical/ds, args.plans/f'{ds}.json')
