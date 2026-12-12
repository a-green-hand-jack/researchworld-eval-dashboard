"""Inner calibration support and archive-component overlap from sealed main cases."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def represented(groups, inner_labels, calibration):
    """An eligible inner validation row is represented only by a different row in fit."""
    flags = np.zeros(len(calibration), dtype=bool)
    for fold in np.unique(inner_labels):
        held = inner_labels[calibration] == fold
        flags[held] = np.isin(groups[calibration[held]], groups[inner_labels != fold])
    return flags


def extract(cases, canonical, out):
    rows = []
    for dataset in ('mteb', 'oll'):
        root = cases / dataset / 'main_r0'
        seal = json.loads((root / 'COMPLETE.json').read_text())
        if seal['partial'] or seal['repeat'] != 0 or seal['setting'] != 'main':
            raise ValueError(f'{root} is not a sealed main run')
        y = pd.read_parquet(canonical / dataset / 'scores.parquet')
        m = pd.read_parquet(canonical / dataset / 'models.parquet').loc[y.index]
        groups = pd.factorize(m.group_link, sort=True)[0]
        for fit in sorted(root.glob('f[0-9]')):
            data = json.loads((fit / 'membership.json').read_text())
            hist = groups[data['train']]
            if np.unique(hist).size != data['train_group_n'] or np.intersect1d(hist, groups[data['test']]).size:
                raise ValueError('Canonical archive groups do not agree with case membership')
            for path in sorted(fit.glob('a*.json')) + [fit / 'deploy.json']:
                episode = json.loads(path.read_text())
                cal = np.asarray(episode['calibration_train_indices'], dtype=int)
                common = dict(dataset=dataset, mode=episode['mode'], outer_fold=fit.name,
                              episode=episode['episode'], n_history_rows=len(hist),
                              n_history_groups=np.unique(hist).size, n_calibration_rows=len(cal),
                              n_calibration_groups=np.unique(hist[cal]).size)
                if len(cal) != episode['calibration_rows'] or common['n_calibration_groups'] != episode['calibration_groups']:
                    raise ValueError('Calibration support does not match sealed fit')
                for policy, labels in data['inner_labels'].items():
                    labels = np.asarray(labels)
                    flag = represented(hist, labels, cal)
                    if policy == 'fva' and flag.any():
                        raise ValueError('Grouped validation unexpectedly trains on a held component')
                    for fold in np.unique(labels):
                        use = labels[cal] == fold
                        n = int(use.sum())
                        hits = int((flag & use).sum())
                        rows.append(common | dict(policy=policy, inner_fold=fold,
                                                  n_fit_rows=int((labels != fold).sum()),
                                                  n_eligible_rows=n,
                                                  n_eligible_groups=np.unique(hist[cal[use]]).size,
                                                  n_represented_rows=hits,
                                                  represented_share=hits/n if n else np.nan))
    by_fold = pd.DataFrame(rows)
    s = (by_fold.groupby(['dataset', 'mode', 'policy'], as_index=False)
         [['n_eligible_rows', 'n_represented_rows']].sum()
         .rename(columns={'n_eligible_rows':'n_eligible_row_episodes',
                          'n_represented_rows':'n_represented_row_episodes'}))
    s['represented_share'] = s.n_represented_row_episodes / s.n_eligible_row_episodes
    out.mkdir(parents=True, exist_ok=True)
    by_fold.to_csv(out / 'calibration_by_fold.csv', index=False, float_format='%.10g')
    s.to_csv(out / 'calibration_representation.csv', index=False, float_format='%.10g')
    print(s.to_string(index=False))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cases', type=Path, required=True)
    p.add_argument('--canonical', type=Path, required=True)
    p.add_argument('--out', type=Path, required=True)
    a = p.parse_args()
    extract(a.cases, a.canonical, a.out)
