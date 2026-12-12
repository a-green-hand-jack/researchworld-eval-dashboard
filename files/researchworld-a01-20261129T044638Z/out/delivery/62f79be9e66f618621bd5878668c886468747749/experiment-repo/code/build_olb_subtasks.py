"""Parse the Open LLM Leaderboard `results` snapshot into a model x sub-task score table (latest run per model/precision).
Usage: build_olb_subtasks.py RESULTS_DIR OUT.parquet"""
import glob, json, os, re, sys
import numpy as np, pandas as pd

root, out = sys.argv[1], sys.argv[2]
BBH = "leaderboard_bbh_"; 
def parse(f):
    d = json.load(open(f))
    r = d["results"]
    ma = d.get("config", {}).get("model_args", "") or ""
    m = re.search(r"dtype=([A-Za-z0-9_.]+)", ma)
    dt = m.group(1) if m else "unknown"
    row = {"eval_name": d["model_name"].replace("/", "_") + "_" + dt, "date": d.get("date"), "file": os.path.relpath(f, root)}
    ife = r.get("leaderboard_ifeval", {})
    row["ifeval/prompt_strict"] = ife.get("prompt_level_strict_acc,none")
    row["ifeval/inst_strict"] = ife.get("inst_level_strict_acc,none")
    for k, v in r.items():
        if k.startswith(BBH) and k != "leaderboard_bbh":
            row["bbh/" + k[len(BBH):]] = v.get("acc_norm,none"); row["se:bbh/" + k[len(BBH):]] = v.get("acc_norm_stderr,none")
        elif k.startswith("leaderboard_math_") and k != "leaderboard_math_hard":
            row["math/" + k[len("leaderboard_math_"):]] = v.get("exact_match,none"); row["se:math/" + k[len("leaderboard_math_"):]] = v.get("exact_match_stderr,none")
        elif k in ("leaderboard_gpqa_diamond", "leaderboard_gpqa_extended", "leaderboard_gpqa_main"):
            row["gpqa/" + k.split("_")[-1]] = v.get("acc_norm,none"); row["se:gpqa/" + k.split("_")[-1]] = v.get("acc_norm_stderr,none")
        elif k.startswith("leaderboard_musr_"):
            row["musr/" + k[len("leaderboard_musr_"):]] = v.get("acc_norm,none"); row["se:musr/" + k[len("leaderboard_musr_"):]] = v.get("acc_norm_stderr,none")
    mp = r.get("leaderboard_mmlu_pro", {})
    row["mmlu_pro/all"] = mp.get("acc,none"); row["se:mmlu_pro/all"] = mp.get("acc_stderr,none")
    # benchmark-level aggregates as reported by the harness (cross-check against `contents`)
    row["agg/bbh"] = r.get("leaderboard_bbh", {}).get("acc_norm,none")
    row["agg/gpqa"] = r.get("leaderboard_gpqa", {}).get("acc_norm,none")
    row["agg/musr"] = r.get("leaderboard_musr", {}).get("acc_norm,none")
    row["agg/math"] = r.get("leaderboard_math_hard", {}).get("exact_match,none")
    row["agg/mmlu_pro"] = mp.get("acc,none")
    row["n:mmlu_pro"] = d.get("n-samples", {}).get("leaderboard_mmlu_pro", {}).get("effective")
    for k, v in d.get("n-samples", {}).items():
        if k.startswith(BBH): row["n:bbh/" + k[len(BBH):]] = v.get("effective")
        elif k.startswith("leaderboard_math_"): row["n:math/" + k[len("leaderboard_math_"):]] = v.get("effective")
        elif k.startswith("leaderboard_gpqa_"): row["n:gpqa/" + k.split("_")[-1]] = v.get("effective")
        elif k.startswith("leaderboard_musr_"): row["n:musr/" + k[len("leaderboard_musr_"):]] = v.get("effective")
        elif k == "leaderboard_ifeval": row["n:ifeval"] = v.get("effective")
    return row

files = sorted(glob.glob(f"{root}/*/*/results_*.json") + glob.glob(f"{root}/*/*/*/results_*.json"))
rows = []
for i, f in enumerate(files):
    try: rows.append(parse(f))
    except Exception as e: print("skip", f, e, file=sys.stderr)
df = pd.DataFrame(rows)
print(len(files), "files ->", len(df), "rows;", df["eval_name"].nunique(), "distinct eval_name")
df = df.sort_values("date").groupby("eval_name", as_index=False).tail(1).reset_index(drop=True)
df.to_parquet(out)
print(df.shape)
