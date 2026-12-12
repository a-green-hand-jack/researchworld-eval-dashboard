"""Item counts n_q per Open LLM headline task from the `n-samples` field of one lm-eval results file (same for every model), and the grid epsilon on the board scale
(one item = 1/n_q accuracy = slope/n_q points on the floor-normalised 0-100 scale; IFEval's board value averages four prompt/instruction metrics, so its eps is an approximation).  python3 code/scripts/07_oll_nq.py OUTJSON"""
import sys, os, glob, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src'))
from paths import DATA, RES
f = sorted(glob.glob(DATA + '/openllm/results_aa81ecc/gpt2/results_*.json'))[0]; ns = json.load(open(f))['n-samples']
groups = {'IFEval': 'leaderboard_ifeval', 'BBH': 'leaderboard_bbh_', 'MATH Lvl 5': 'leaderboard_math_', 'GPQA': 'leaderboard_gpqa_', 'MUSR': 'leaderboard_musr_', 'MMLU-PRO': 'leaderboard_mmlu_pro'}
nq = {t: int(sum(v['effective'] for k, v in ns.items() if k.startswith(p))) for t, p in groups.items()}
d = pd.read_parquet(DATA + '/openllm/contents.parquet'); out = {}
for t in nq:
    raw, nrm = d[t + ' Raw'].values.astype(float), d[t].values.astype(float); k = np.polyfit(raw, nrm, 1)[0]   # points of the board scale per unit raw accuracy (x100 -> /100)
    out[t] = dict(n_q=nq[t], slope_norm_per_raw=float(k), eps_board_points=float(k / nq[t]))     # raw columns are fractions; the board column is slope x raw
json.dump(dict(source=os.path.relpath(f, DATA), tasks=out), open(sys.argv[1], 'w'), indent=1); print(json.dumps(out, indent=1))
