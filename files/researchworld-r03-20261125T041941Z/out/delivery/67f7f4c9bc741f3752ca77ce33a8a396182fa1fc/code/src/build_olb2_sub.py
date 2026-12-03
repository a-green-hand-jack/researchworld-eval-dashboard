"""Open LLM Leaderboard v2, per-subtask board (experiment-repo#11, finding 2): 23 BBH tasks, 3 GPQA subsets, 7 MATH level-5 subjects, 3 MUSR tasks,
IFEval and MMLU-Pro = 38 raw benchmark columns for every model whose results file exists, joined with the leaderboard contents table (data_proc/olb2_contents.parquet)
for family, date and size.  Raw files: HF dataset open-llm-leaderboard/results @aa81ecc38fdc5708254b833923368970efdf5ef5, one file per model (latest run),
downloaded to <raw dir>; scores are the raw metric of each task (acc_norm for BBH/GPQA/MUSR, exact_match for MATH, prompt_level_strict_acc for IFEval, acc for MMLU-Pro),
no normalisation.   python3 -I src/build_olb2_sub.py <raw dir> [out.csv]"""
import json, os, sys
import pandas as pd

raw = sys.argv[1]; out = sys.argv[2] if len(sys.argv) > 2 else "data_proc/olb2_sub_scores.csv"
METRIC = {"leaderboard_bbh_": "acc_norm,none", "leaderboard_gpqa_": "acc_norm,none", "leaderboard_math_": "exact_match,none", "leaderboard_musr_": "acc_norm,none"}
AGG = {"leaderboard_bbh", "leaderboard_gpqa", "leaderboard_math_hard", "leaderboard_musr", "leaderboard"}
rows = {}
for fn in sorted(os.listdir(raw)):
    d = json.load(open(os.path.join(raw, fn)))
    r = d["results"]; s = {}
    for t, v in r.items():
        if t in AGG:
            continue
        if t == "leaderboard_ifeval": s["ifeval"] = v.get("prompt_level_strict_acc,none")
        elif t == "leaderboard_mmlu_pro": s["mmlu_pro"] = v.get("acc,none")
        else:
            for pre, m in METRIC.items():
                if t.startswith(pre):
                    s[t[len("leaderboard_"):]] = v.get(m)
    s = {k: (float(x) if isinstance(x, (int, float)) else None) for k, x in s.items()}
    name = fn.split("@results_")[0].replace("@", "/")
    rows[name] = s
X = pd.DataFrame(rows).T
print(X.shape, "models x columns; missing fraction", float(X.isna().mean().mean()))
X.index.name = "fullname"
X.to_csv(out)
