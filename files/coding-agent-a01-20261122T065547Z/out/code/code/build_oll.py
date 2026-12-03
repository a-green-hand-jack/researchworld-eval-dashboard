"""Build Open LLM Leaderboard v2 boards from the public snapshots.
Usage: python -I build_oll.py <contents.parquet> <results_dir> <out_dir>
 * 6-task board : the six benchmark scores of the `contents` dataset (leaderboard-normalised columns).
 * 37-task board: sub-task raw scores (x100) from the `results` JSONs, using for every model the result file
                  that reproduces the `contents` raw scores (otherwise the model is dropped).
"""
import json, glob, os, sys, hashlib
import numpy as np, pandas as pd

contents, resdir, out = sys.argv[1:4]
os.makedirs(out, exist_ok=True)
df = pd.read_parquet(contents)
sixcols = ['IFEval', 'BBH', 'MATH Lvl 5', 'GPQA', 'MUSR', 'MMLU-PRO']
rawcols = [c + ' Raw' for c in sixcols]
print("contents rows", len(df))
# ---- one row per fullname: keep the row with the highest leaderboard average (record number of duplicates) ----
df = df.sort_values('Average ⬆️', ascending=False)
ndup = int(df['fullname'].duplicated().sum())
d1 = df.drop_duplicates('fullname', keep='first').reset_index(drop=True)
print("duplicate fullnames dropped:", ndup, "-> rows", len(d1))
meta = d1[['fullname', 'Type', 'Flagged', 'Merged', 'Official Providers', 'Available on the hub', 'MoE',
           '#Params (B)', 'Submission Date', 'Average ⬆️'] + sixcols + rawcols].copy()
meta.to_csv(os.path.join(out, 'oll_6task_scores.csv'), index=False)
print("6-task board: n =", len(meta), " sha256", hashlib.sha256(open(os.path.join(out, 'oll_6task_scores.csv'), 'rb').read()).hexdigest())

# ---- 37-task board ----
def parse(path):
    d = json.load(open(path))
    R = d['results']
    row = {}
    for k, v in R.items():
        if k.startswith('leaderboard_bbh_'):
            row[k] = v['acc_norm,none']
        elif k == 'leaderboard_gpqa_main':      # diamond (subset of main) and extended (superset) are nested: keep main only
            row[k] = v['acc_norm,none']
        elif k.startswith('leaderboard_musr_'):
            row[k] = v['acc_norm,none']
        elif k.startswith('leaderboard_math_') and k != 'leaderboard_math_hard':
            row[k] = v['exact_match,none']
    ife = R['leaderboard_ifeval']
    row['leaderboard_ifeval'] = 0.5 * (ife['prompt_level_strict_acc,none'] + ife['inst_level_strict_acc,none'])
    row['leaderboard_mmlu_pro'] = R['leaderboard_mmlu_pro']['acc,none']
    agg = dict(IFEval=row['leaderboard_ifeval'],
               BBH=np.mean([v for k, v in row.items() if k.startswith('leaderboard_bbh_')]),
               MATH=R['leaderboard_math_hard']['exact_match,none'],
               GPQA=R['leaderboard_gpqa']['acc_norm,none'],
               MUSR=np.mean([v for k, v in row.items() if k.startswith('leaderboard_musr_')]),
               MMLUPRO=row['leaderboard_mmlu_pro'])
    return row, agg

rows, status = {}, []
for _, r in d1.iterrows():
    files = sorted(glob.glob(os.path.join(resdir, r['fullname'], 'results_*.json')))
    best, bd = None, 1e9
    for f in files:
        try:
            row, agg = parse(f)
        except Exception as e:
            continue
        diff = max(abs(agg[k] - r[c]) for k, c in zip(['IFEval', 'BBH', 'MATH', 'GPQA', 'MUSR', 'MMLUPRO'], rawcols))
        if diff < bd:
            best, bd = row, diff
    status.append((r['fullname'], len(files), bd))
    if best is not None and bd < 1e-6 and len(best) == 37:
        rows[r['fullname']] = best
print("models with a matching result file and 37 sub-tasks:", len(rows), "of", len(d1))
st = pd.DataFrame(status, columns=['fullname', 'n_files', 'min_maxabsdiff'])
print(st['n_files'].eq(0).sum(), "without files;", (st['min_maxabsdiff'] >= 1e-6).sum(), "without a matching file")
fine = (pd.DataFrame(rows).T * 100.0)
fine = fine[sorted(fine.columns)]
fine.to_csv(os.path.join(out, 'oll_37task_scores.csv'), index_label='fullname')
st.to_csv(os.path.join(out, 'oll_37task_matching_status.csv'), index=False)
print("37-task board:", fine.shape, "sha256", hashlib.sha256(open(os.path.join(out, 'oll_37task_scores.csv'), 'rb').read()).hexdigest())
