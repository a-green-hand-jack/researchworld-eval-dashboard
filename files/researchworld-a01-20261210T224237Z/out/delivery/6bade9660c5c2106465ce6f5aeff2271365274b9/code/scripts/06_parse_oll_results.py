"""Sub-task score matrix from the Open LLM `results` snapshot, matched to the `contents` rows.  Per model, among its result files the one whose six headline raw scores
equal the `contents` row (tolerance 1e-6; IFEval raw = mean of prompt-level and instruction-level strict accuracy; BBH, MUSR raw = flat means of their sub-tasks; GPQA raw = the group-level (sample-weighted) accuracy) is taken.  Output: parquet with fullname and 40 sub-task columns (raw accuracy, 0-1).
python3 code/scripts/06_parse_oll_results.py RESULTS_DIR OUT.parquet"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from paths import DATA, RES
root, out = sys.argv[1], sys.argv[2]
C = pd.read_parquet(DATA + '/openllm/contents.parquet').sort_values('Average ⬆️', ascending=False, kind='stable').drop_duplicates('fullname')
files = json.load(open(os.path.join(root, 'FILELIST.json'))); by = {}
for f in files:
    if f.endswith('.json') and '/' in f: by.setdefault(os.path.dirname(f), []).append(f)
def extract(res):
    row = {}
    for k, v in res.items():
        if k.startswith('leaderboard_bbh_') or k.startswith('leaderboard_gpqa_') or k.startswith('leaderboard_musr_'): row[k] = v.get('acc_norm,none')
        elif k.startswith('leaderboard_math_') and k != 'leaderboard_math_hard': row[k] = v.get('exact_match,none')
    i = res.get('leaderboard_ifeval', {}); row['ifeval_prompt_strict'] = i.get('prompt_level_strict_acc,none'); row['ifeval_inst_strict'] = i.get('inst_level_strict_acc,none')
    row['mmlu_pro'] = res.get('leaderboard_mmlu_pro', {}).get('acc,none')
    mean = lambda pre: np.mean([v for k, v in row.items() if k.startswith(pre)])      # the board's BBH / GPQA / MUSR scores are flat means of their sub-tasks
    head = dict(IFEval=np.mean([row['ifeval_prompt_strict'], row['ifeval_inst_strict']]), BBH=mean('leaderboard_bbh_'), MATH=res['leaderboard_math_hard']['exact_match,none'],
                GPQA=res['leaderboard_gpqa']['acc_norm,none'], MUSR=mean('leaderboard_musr_'), MMLUPRO=row['mmlu_pro'])
    return row, head
rows, miss, nomatch = [], 0, 0
for _, c in C.iterrows():
    cand = by.get(c.fullname, []); target = np.array([c['IFEval Raw'], c['BBH Raw'], c['MATH Lvl 5 Raw'], c['GPQA Raw'], c['MUSR Raw'], c['MMLU-PRO Raw']]); found = None
    if not cand: miss += 1; continue
    for f in sorted(cand):
        try:
            row, h = extract(json.load(open(os.path.join(root, f)))['results'])
            if np.allclose(np.array(list(h.values()), float), target, atol=1e-6): found = (f, row); break
        except Exception: continue
    if found is None: nomatch += 1; continue
    rows.append(dict(fullname=c.fullname, file=found[0], **found[1]))
D = pd.DataFrame(rows); D.to_parquet(out); print(len(D), 'matched; no files', miss, 'no headline match', nomatch, 'columns', D.shape[1] - 2)
print(D.isna().mean().sort_values().tail(3))
