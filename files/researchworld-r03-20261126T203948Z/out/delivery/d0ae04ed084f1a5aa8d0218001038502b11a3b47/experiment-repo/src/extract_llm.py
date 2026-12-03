"""Model x task matrices from the Open LLM Leaderboard result files fetched by fetch_llm.py.
usage: python -m src.extract_llm RAW_DIR PROC_DIR  -> PROC_DIR/olb2_long.parquet, olb1_long.parquet (model, task, score, bench) + olb{1,2}_models.parquet (model, stamp)
v2 (40 columns): BBH x24 (acc_norm), GPQA x3 (acc_norm), MATH-hard x7 (exact_match), MUSR x3 (acc_norm), IFEval prompt-level and instruction-level strict accuracy, MMLU-PRO (acc)
v1 (63 columns): ARC-challenge (acc_norm), HellaSwag (acc_norm), MMLU x57 (acc), TruthfulQA mc2, Winogrande (acc), GSM8K (acc)
Several result files per model: the one with the most tasks, then the latest stamp. Scores x100."""
import sys, os, json
import numpy as np, pandas as pd


def v2_cells(res):
    out = {}
    for k, v in res.items():
        if k.startswith('leaderboard_bbh_'): out[k[len('leaderboard_'):]] = ('bbh', v['acc_norm,none'])
        elif k in ('leaderboard_gpqa_diamond', 'leaderboard_gpqa_extended', 'leaderboard_gpqa_main'): out[k[len('leaderboard_'):]] = ('gpqa', v['acc_norm,none'])
        elif k.startswith('leaderboard_math_') and k != 'leaderboard_math_hard': out[k[len('leaderboard_'):]] = ('math', v['exact_match,none'])
        elif k.startswith('leaderboard_musr_'): out[k[len('leaderboard_'):]] = ('musr', v['acc_norm,none'])
        elif k == 'leaderboard_ifeval':
            out['ifeval_prompt_strict'] = ('ifeval', v['prompt_level_strict_acc,none']); out['ifeval_inst_strict'] = ('ifeval', v['inst_level_strict_acc,none'])
        elif k == 'leaderboard_mmlu_pro': out['mmlu_pro'] = ('mmlu_pro', v['acc,none'])
    return out


def v1_cells(res):
    out = {}
    for k, v in res.items():
        t = k.split('|')
        if len(t) < 3: continue
        n = t[1]
        if n == 'arc:challenge': out['arc'] = ('arc', v['acc_norm'])
        elif n == 'hellaswag': out['hellaswag'] = ('hellaswag', v['acc_norm'])
        elif n.startswith('hendrycksTest-'): out['mmlu_' + n[len('hendrycksTest-'):]] = ('mmlu', v['acc'])
        elif n == 'truthfulqa:mc': out['truthfulqa'] = ('truthfulqa', v['mc2'])
        elif n == 'winogrande': out['winogrande'] = ('winogrande', v['acc'])
        elif n == 'gsm8k': out['gsm8k'] = ('gsm8k', v['acc'])
    return out


def build(raw, v):
    best = {}
    for l in open(os.path.join(raw, f'{v}.jsonl')):
        r = json.loads(l); cells = (v2_cells if v == 'v2' else v1_cells)(r['results'])
        key = (len(cells), r['stamp'])
        if r['model'] not in best or key > best[r['model']][0]: best[r['model']] = (key, cells)
    rows = [(m, t, 100 * s, b) for m, (_, cells) in best.items() for t, (b, s) in cells.items()]
    L = pd.DataFrame(rows, columns=['model', 'task', 'score', 'bench'])
    M = pd.DataFrame([(m, k[1], k[0]) for m, (k, _) in best.items()], columns=['model', 'stamp', 'n_tasks'])
    return L, M


if __name__ == '__main__':
    raw, proc = sys.argv[1:3]
    for v, name in (('v2', 'olb2'), ('v1', 'olb1')):
        L, M = build(raw, v)
        L.to_parquet(os.path.join(proc, f'{name}_long.parquet')); M.to_parquet(os.path.join(proc, f'{name}_models.parquet'))
        X = L.pivot(index='model', columns='task', values='score')
        print(name, X.shape, 'complete rows', int(X.notna().all(1).sum()), 'density', round(float(X.notna().mean().mean()), 4), 'n_tasks counts', M.n_tasks.value_counts().to_dict())
