"""Build model x subtask matrices from Open LLM Leaderboard `results` (raw lm-eval JSONs).

Usage: python code/build_oll_fine.py <results_clone_dir> <contents.parquet> <out_csv>
One row per `contents` eval_name (model+precision); the results file is matched by
(model_name, precision) and the latest file is used. Metrics as in the leaderboard:
BBH/GPQA/MuSR acc_norm, MATH exact_match, IFEval prompt_level_strict_acc, MMLU-Pro acc.
"""
import json, sys, re
from pathlib import Path
import pandas as pd

def metric(task, r):
    if task.startswith(("leaderboard_bbh_", "leaderboard_gpqa_", "leaderboard_musr_")):
        return r.get("acc_norm,none")
    if task.startswith("leaderboard_math_") and task.endswith("_hard"):
        return r.get("exact_match,none")
    if task == "leaderboard_ifeval":
        return r.get("prompt_level_strict_acc,none")
    if task == "leaderboard_mmlu_pro":
        return r.get("acc,none")
    return None

def main(root, contents, out):
    c = pd.read_parquet(contents)
    rows = {}
    for f in Path(root).rglob("*.json"):
        if ".git" in f.parts or not f.name.startswith("results_"):
            continue
        try:
            d = json.loads(f.read_text())
        except Exception:
            continue
        name = d.get("model_name")
        if not name: continue
        dtype = d.get("config", {}).get("model_dtype", "")
        key = (name, str(dtype).replace("torch.", ""))
        vals = {t: metric(t, r) for t, r in d["results"].items()}
        vals = {t: v for t, v in vals.items() if v is not None and isinstance(v, (int, float))}
        date = d.get("date") or 0
        if key not in rows or date > rows[key][0]:
            rows[key] = (date, vals, f.relative_to(root).as_posix())
    recs = []
    for _, r in c.iterrows():
        k = (r["fullname"], str(r["Precision"]))
        if k in rows:
            recs.append({"eval_name": r["eval_name"], "file": rows[k][2], **rows[k][1]})
    df = pd.DataFrame(recs).set_index("eval_name")
    print("contents", len(c), "matched", len(df), df.shape)
    df.to_csv(out)

if __name__ == "__main__":
    main(*sys.argv[1:4])
