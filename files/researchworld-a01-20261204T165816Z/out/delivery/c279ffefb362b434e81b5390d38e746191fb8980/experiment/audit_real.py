"""Independent reranking of real witnesses and exhaustive real-board OLL spot checks."""
from __future__ import annotations

import argparse
from itertools import combinations
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from boards import SCALE, load

SEED = 312031


def rerank(x: np.ndarray, i: int, hi: np.ndarray, idx: np.ndarray, rule: str, strict: bool) -> bool:
    # Rerank the full field without the production solver, rival screen or Borda delta arithmetic.
    s = x.copy()
    s[i, idx] = hi[idx]
    if rule == 'mean':
        total = s.sum(axis=1)
    elif rule == 'median':
        y = np.sort(s, axis=1)
        total = y[:, (s.shape[1] - 1) // 2] + y[:, s.shape[1] // 2]
    else:
        total = (2 * rankdata(s, method='average', axis=0)).astype(np.int64).sum(axis=1)
    margin = total[i] - np.delete(total, i).max()
    return bool(margin > 0 if strict else margin >= 0)


def audit(data: Path, results: Path) -> None:
    rng = np.random.default_rng(SEED)
    out = {}
    for name in ('helm', 'oll'):
        c = pd.read_parquet(results / f'{name}_cases.parquet')
        c['status'] = np.sign(c.k)
        base = c.query("variant == 'published' and cap_mode == 'absolute' and tie == 'cofirst' and omitted_task == ''")
        groups = list(base.groupby(['cap', 'rule', 'status'], sort=True))
        groups.extend(c.drop(base.index).groupby(['variant', 'cap_mode', 'tie', 'rule', 'status'], sort=True))
        samples = [g.index[int(rng.integers(len(g)))] for _, g in groups]
        assert len(set(samples)) == len(samples)
        # Include every case sent to the MILP, not only the randomly sampled profiles.
        samples = sorted(set(samples) | set(c.index[c.solver.str.startswith('borda_milp')]))
        chosen = c.loc[samples]
        all_scores = {v: load(data, name, v) for v in chosen.variant.unique()}
        exhaustive, subsets_checked = 0, 0
        for case in chosen.itertuples(index=False):
            matrix = all_scores[case.variant]
            if case.omitted_task:
                matrix = matrix.omit(matrix.tasks.index(case.omitted_task))
            x = matrix.scores
            i = int(np.flatnonzero(matrix.ids == case.entry)[0])
            # Independent formulas, using integer ticks throughout as specified by the design.
            target = x[i]
            cap = case.cap
            gain = np.minimum(SCALE // 100 * cap, SCALE - target) if case.cap_mode == 'absolute' else ((SCALE - target) * cap) // 100
            hi = target + gain
            strict = case.tie == 'strict'
            if case.k < 0:
                assert not rerank(x, i, hi, np.arange(case.m), case.rule, strict), case
            else:
                idx = np.array([j for j in range(case.m) if case.witness_mask & (1 << j)], dtype=int)
                assert len(idx) == case.k and gain[idx].sum() == case.witness_gain_ticks, case
                assert rerank(x, i, hi, idx, case.rule, strict), case
            if name == 'oll':
                # This loop enumerates every smaller support if feasible, and all supports if infeasible.
                checked = 0
                for k in range(case.m + 1 if case.k < 0 else case.k):
                    for s in combinations(range(case.m), k):
                        checked += 1
                        assert not rerank(x, i, hi, np.array(s, dtype=int), case.rule, strict), case
                exhaustive += 1
                subsets_checked += checked
        out[name] = dict(direct_reranking_cases=len(samples), exhaustive_cost_cases=exhaustive,
                         lower_cost_masks_independently_checked=subsets_checked,
                         selected_milp_case_count=int(chosen.solver.str.startswith('borda_milp').sum()))
    out['sampling_seed'] = SEED
    (results / 'validation.json').write_text(json.dumps(out, indent=2) + '\n')
    print(out)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, default=Path('data'))
    parser.add_argument('--results', type=Path, default=Path('results'))
    args = parser.parse_args()
    audit(args.data, args.results)
