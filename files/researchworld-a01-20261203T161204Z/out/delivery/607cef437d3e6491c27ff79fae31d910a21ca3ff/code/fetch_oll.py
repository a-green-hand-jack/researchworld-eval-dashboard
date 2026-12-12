"""Fetch the Open LLM Leaderboard snapshots pinned in data.md and compact the per-model result JSONs.

Usage: python fetch_oll.py OUT_DIR
  OUT_DIR/contents.parquet            (open-llm-leaderboard/contents @ CONTENTS_SHA)
  OUT_DIR/results_compact.jsonl       (open-llm-leaderboard/results  @ RESULTS_SHA, one line per result file:
                                       path, date, per-subtask metric values, stderr and n-samples)
  OUT_DIR/MANIFEST.sha256
The raw results repo is fetched with git at the pinned commit (shallow).
"""
import concurrent.futures as cf, hashlib, json, os, subprocess, sys, urllib.request

CONTENTS_SHA = "9c09a7cae43334062a82cb164f2ef255013dafa2"
RESULTS_SHA = "aa81ecc38fdc5708254b833923368970efdf5ef5"
HF = "https://huggingface.co"

# lm-eval task key -> metric used by the Open LLM Leaderboard v2 for that task
def metric_for(task):
    if task.startswith("leaderboard_ifeval"):
        return "prompt_level_strict_acc,none"
    if task.startswith("leaderboard_math"):
        return "exact_match,none"
    if task == "leaderboard_mmlu_pro":
        return "acc,none"
    return "acc_norm,none"


def compact_one(args):
    root, path = args
    d = json.load(open(os.path.join(root, path)))
    res, ns = d.get("results", {}), d.get("n-samples", {})
    tasks = {}
    for t, v in res.items():
        if t.startswith("leaderboard_") and t != "leaderboard":
            m = metric_for(t)
            if m in v:
                tasks[t] = [v[m], v.get(m.replace(",", "_stderr,"), None), (ns.get(t) or {}).get("effective")]
    return {"path": path, "model_name": d.get("model_name"), "date": d.get("date"),
            "end_time": d.get("end_time"), "tasks": tasks}


def git(*a, cwd):
    subprocess.run(["git", *a], cwd=cwd, check=True)


def main(out):
    os.makedirs(out, exist_ok=True)
    cp = os.path.join(out, "contents.parquet")
    if not os.path.exists(cp):
        url = f"{HF}/datasets/open-llm-leaderboard/contents/resolve/{CONTENTS_SHA}/data/train-00000-of-00001.parquet"
        urllib.request.urlretrieve(url, cp)
    jp = os.path.join(out, "results_compact.jsonl")
    repo = os.path.join(out, "results_git")  # raw snapshot (about 1.2 GB unpacked); can be deleted afterwards
    if not os.path.exists(os.path.join(repo, ".git")):
        os.makedirs(repo, exist_ok=True)
        git("init", "-q", cwd=repo)
        git("remote", "add", "origin", f"{HF}/datasets/open-llm-leaderboard/results", cwd=repo)
        git("fetch", "--depth", "1", "origin", RESULTS_SHA, cwd=repo)
        git("checkout", "-q", "FETCH_HEAD", cwd=repo)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    assert head == RESULTS_SHA, head
    paths = sorted(os.path.relpath(os.path.join(dp, f), repo)
                   for dp, dn, fn in os.walk(repo) if ".git" not in dp.split(os.sep)
                   for f in fn if f.endswith(".json"))
    print(len(paths), "result files", flush=True)
    with open(jp, "w") as f, cf.ProcessPoolExecutor(4) as ex:
        for rec in ex.map(compact_one, [(repo, p) for p in paths], chunksize=64):
            f.write(json.dumps(rec) + "\n")
    with open(os.path.join(out, "MANIFEST.sha256"), "w") as m:
        for fn in ("contents.parquet", "results_compact.jsonl"):
            m.write(hashlib.sha256(open(os.path.join(out, fn), "rb").read()).hexdigest() + "  " + fn + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
