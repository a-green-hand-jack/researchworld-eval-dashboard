"""Build the analysis boards (CSV) from the raw downloads.
Usage: build_boards.py RAW_DIR OUT_DIR
RAW_DIR: helm/ (fetch_helm.py output), contents.parquet (fetch_contents.py), olb_subtasks.parquet (fetch_olb_results.py)
Writes OUT_DIR/{helm_scores,helm_neval,olb_main,olb_fine,olb_fine_meta}.csv and OUT_DIR/boards_manifest.json."""
import json, glob, os, sys, hashlib
import numpy as np, pandas as pd

raw, out = sys.argv[1:3]
os.makedirs(out, exist_ok=True)
man = {}

# ---- HELM MMLU v1.13.0: 79 models x 57 subjects, EM (accuracy)
EM, NE = {}, {}
for f in sorted(glob.glob(f"{raw}/helm/groups/mmlu_*.json")):
    if f.endswith("mmlu_subjects.json"): continue
    t = json.load(open(f))[0]; s = t["title"].replace("subject: ", "")
    for r in t["rows"]:
        EM.setdefault(r[0]["value"], {})[s] = r[1]["value"]
    NE[s] = {r[0]["value"]: r[3]["value"] for r in t["rows"]}
helm = pd.DataFrame(EM).T.sort_index()
helm = helm[sorted(helm.columns)]
ne = pd.DataFrame(NE).T.sort_index()
assert ne.nunique(axis=1).max() == 1                # same eval set size for every model
helm.to_csv(f"{out}/helm_scores.csv"); ne.iloc[:, 0].rename("n_eval").to_csv(f"{out}/helm_neval.csv")
off = {r[0]["value"]: r[1]["value"] for r in json.load(open(f"{raw}/helm/groups/mmlu.json"))[0]["rows"]}
man["helm"] = dict(shape=list(helm.shape), release=json.load(open(f"{raw}/helm/summary.json")),
                   max_abs_diff_official_EM_vs_macro_mean=float((pd.Series(off) - helm.mean(axis=1)).abs().max()))

# ---- Open LLM Leaderboard
c = pd.read_parquet(f"{raw}/contents.parquet")
o = pd.read_parquet(f"{raw}/olb_subtasks.parquet")
bench = ["IFEval", "BBH", "MATH Lvl 5", "GPQA", "MUSR", "MMLU-PRO"]
meta = ["fullname", "Type", "Architecture", "Precision", "#Params (B)", "Hub License", "Available on the hub", "MoE", "Flagged",
        "Merged", "Official Providers", "Submission Date", "Upload To Hub Date", "Generation", "Base Model", "Average ⬆️"]
main = c[meta + bench].copy()
main.to_csv(f"{out}/olb_main.csv", index=False)
man["olb_main"] = dict(shape=list(main.shape), n_unique_fullname=int(main.fullname.nunique()))

# fine board: normalise sub-tasks exactly as the leaderboard (docs: (raw - 1/num_choices)/(1 - 1/num_choices), clipped at 0)
NCH = dict(boolean_expressions=2, causal_judgement=2, date_understanding=6, disambiguation_qa=3, formal_fallacies=2,
           geometric_shapes=11, hyperbaton=2, logical_deduction_five_objects=5, logical_deduction_seven_objects=7,
           logical_deduction_three_objects=3, movie_recommendation=6, navigate=2, object_counting=19,
           penguins_in_a_table=5, reasoning_about_colored_objects=18, ruin_names=6, salient_translation_error_detection=6,
           snarks=2, sports_understanding=2, temporal_sequences=4, tracking_shuffled_objects_five_objects=5,
           tracking_shuffled_objects_seven_objects=7, tracking_shuffled_objects_three_objects=3, web_of_lies=2)
MUSR = {"murder_mysteries": 2, "object_placements": 5, "team_allocation": 3}
MATH = ["algebra", "counting_and_prob", "geometry", "intermediate_algebra", "num_theory", "prealgebra", "precalculus"]
o = o.drop_duplicates("model")
d = c[["fullname"] + bench].merge(o, left_on="fullname", right_on="model", how="inner")
def norm(x, k):
    lb = 1.0 / k; return np.clip((x - lb) / (1 - lb), 0, None) * 100
tasks, nitems, group, weight = {}, {}, {}, {}
for k, n in NCH.items():
    tasks[f"BBH:{k}"] = norm(d[f"leaderboard_bbh_{k}"], n); nitems[f"BBH:{k}"] = d[f"n__leaderboard_bbh_{k}"]; group[f"BBH:{k}"] = "BBH"
for k, n in MUSR.items():
    tasks[f"MUSR:{k}"] = norm(d[f"leaderboard_musr_{k}"], n); nitems[f"MUSR:{k}"] = d[f"n__leaderboard_musr_{k}"]; group[f"MUSR:{k}"] = "MUSR"
for k in MATH:
    tasks[f"MATH:{k}"] = d[f"leaderboard_math_{k}_hard"] * 100; nitems[f"MATH:{k}"] = d[f"n__leaderboard_math_{k}_hard"]; group[f"MATH:{k}"] = "MATH Lvl 5"
for b, col in [("GPQA", "GPQA"), ("IFEval", "IFEval"), ("MMLU-PRO", "MMLU-PRO")]:      # single tasks: official normalised score
    tasks[b] = d[col]; group[b] = col
nitems["GPQA"] = d["n__leaderboard_gpqa_diamond"] + d["n__leaderboard_gpqa_extended"] + d["n__leaderboard_gpqa_main"]
nitems["IFEval"] = d["n__leaderboard_ifeval"]; nitems["MMLU-PRO"] = d["n__leaderboard_mmlu_pro"]
fine = pd.DataFrame(tasks); fine.insert(0, "fullname", d["fullname"].values)
# consistency: benchmark rebuilt from sub-tasks vs the official `contents` value
mrows = np.array([int(x) for x in [d[f"n__leaderboard_math_{k}_hard"].iloc[0] for k in MATH]]); mw = mrows / mrows.sum()
rec = pd.DataFrame({
    "BBH": fine[[t for t in tasks if t.startswith("BBH:")]].mean(axis=1),
    "MUSR": fine[[t for t in tasks if t.startswith("MUSR:")]].mean(axis=1),
    "MATH Lvl 5": (fine[[t for t in tasks if t.startswith("MATH:")]] * mw).sum(axis=1)})
dev = (rec - d[["BBH", "MUSR", "MATH Lvl 5"]].values).abs()
fine["consistent"] = (dev.max(axis=1) < 1e-4).values
fine.to_csv(f"{out}/olb_fine.csv", index=False)
pd.DataFrame({"task": list(tasks), "group": [group[t] for t in tasks], "n_items": [nitems[t].iloc[0] for t in tasks],
              "math_weight": [dict(zip(MATH, mw)).get(t.split(":")[1]) if t.startswith("MATH:") else None for t in tasks]}
             ).to_csv(f"{out}/olb_fine_meta.csv", index=False)
man["olb_fine"] = dict(n_models=len(fine), n_tasks=len(tasks), n_consistent=int(fine.consistent.sum()),
                       max_dev_consistent=float(dev[fine.consistent.values].max().max()))
man["raw_sha256"] = {os.path.basename(p): hashlib.sha256(open(p, "rb").read()).hexdigest()
                     for p in [f"{raw}/contents.parquet", f"{raw}/olb_subtasks.parquet"]}
json.dump(man, open(f"{out}/boards_manifest.json", "w"), indent=1, default=str)
print(json.dumps(man, indent=1, default=str))
