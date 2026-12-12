"""C6 coverage check of the Open LLM sub-task matrix: models of the board (contents, 4497 after dedupe) matched to a `results` file, models with all 40 sub-tasks, number of result files per model, choice rule.
python3 code/scripts/52_coverage.py OUT.json"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import load_oll
O = load_oll(DATA + '/openllm/contents.parquet'); M = pd.read_parquet(DATA + '/openllm/subtask_matrix.parquet'); files = json.load(open(DATA + '/openllm/results_aa81ecc/FILELIST.json'))
per = pd.Series([os.path.dirname(f) for f in files if f.endswith('.json') and '/' in f]).value_counts()
sub = [c for c in M.columns if c not in ('fullname', 'file')]
ful = set(M.fullname); inb = [x in ful for x in O.models]; full = M[sub].notna().all(1)
out = dict(board_models=int(O.n), matched_models=int(sum(inb)), unmatched_models=int(O.n - sum(inb)), n_subtasks=len(sub), models_with_all_subtasks=int(full.sum()), results_files=int(len([f for f in files if f.endswith('.json')])),
           models_with_result_files=int(len(per)), models_with_multiple_files=int((per > 1).sum()), max_files_per_model=int(per.max()),
           choice_rule='per model, among its result files the first (sorted by file name) whose six headline raw scores equal the contents row within 1e-6 (IFEval raw = mean of prompt- and instruction-level strict accuracy); models without such a file are dropped from the sub-task claim',
           subtasks_per_group={g: int(sum(c.startswith(p) for c in sub)) for g, p in [('BBH', 'leaderboard_bbh'), ('GPQA', 'leaderboard_gpqa'), ('MATH', 'leaderboard_math'), ('MUSR', 'leaderboard_musr'), ('IFEval', 'ifeval'), ('MMLU-PRO', 'mmlu_pro')]})
json.dump(out, open(sys.argv[1], 'w'), indent=1); print(json.dumps(out, indent=1))
