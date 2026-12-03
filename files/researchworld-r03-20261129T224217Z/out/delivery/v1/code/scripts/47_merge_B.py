"""Correction of the Setting-B k-slope results (issues experiment-repo#6, #7).

python scripts/47_merge_B.py <dir with the *_B_common.csv written by `32_results.py --common_B 40`> <results dir>

* copies curves/reference/kstar/gap_closed/cost_curves _B_common.csv (one fixed set of test models for every k) into the results directory;
* in reference.csv, kstar.csv, gap_closed.csv (and shift.csv, h1.csv when the directory holds their _B_common files, issue #8) replaces the Setting-B rows by the common-set rows and adds a column test_set ('all test models' for A and OLL;
  'B common (>= 40 candidates)' for B).  Reason: the first export read the B floor at the smallest k (one or two models, selector `all` is logged at each model's own number
  of candidates) and G(k) mixed test sets that shrink with k.  A and OLL are untouched (single k, fixed test set); paired.csv, curves.csv and cost_curves.csv keep the all-available-at-k B rows.
"""
import sys, os, shutil, pandas as pd

src, dst = sys.argv[1], sys.argv[2]
def read(p):
    hdr = [l for l in open(p) if l.startswith('#')]
    return hdr, pd.read_csv(p, comment='#')
for n in ('curves', 'reference', 'kstar', 'gap_closed', 'cost_curves'):
    if os.path.exists(os.path.join(src, n + '_B_common.csv')): shutil.copy(os.path.join(src, n + '_B_common.csv'), os.path.join(dst, n + '_B_common.csv'))
MERGE = [n for n in ('reference', 'kstar', 'gap_closed', 'shift', 'h1') if os.path.exists(os.path.join(src, n + '_B_common.csv'))]
for n in MERGE:
    if n in ('shift', 'h1'): shutil.copy(os.path.join(src, n + '_B_common.csv'), os.path.join(dst, n + '_B_common.csv'))
    h, main = read(os.path.join(dst, n + '.csv'))
    if 'test_set' not in main.columns:
        isB = main.setting == 'B'
        keep = main[~isB].copy(); keep['test_set'] = 'all test models'
    else:
        keep = main[main.test_set != 'B common (>= 40 candidates)'].copy(); keep = keep[~((keep.setting == 'B'))]
    _, com = read(os.path.join(src, n + '_B_common.csv'))
    com = com.copy(); com['test_set'] = 'B common (>= 40 candidates)'
    out = pd.concat([keep, com], ignore_index=True)
    with open(os.path.join(dst, n + '.csv'), 'w') as f:
        f.write(''.join(h))
        f.write('# CORRECTED (scripts/47_merge_B.py): Setting-B rows come from the common test set (models with >= 40 candidate benchmarks, the same models at every k) with the floor read per model; see docs/deviations.md item 19\n')
        out.to_csv(f, index=False, float_format='%.6g')
    print(n, len(main), '->', len(out))
