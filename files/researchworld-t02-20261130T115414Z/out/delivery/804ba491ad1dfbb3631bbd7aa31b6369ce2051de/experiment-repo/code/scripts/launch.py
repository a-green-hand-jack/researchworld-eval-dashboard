"""Start jobs of code/specs/jobs/index.json on local-compute (one CPU each), skipping jobs already running or finished.

usage (repo root): python3 code/scripts/launch.py NAME_OR_GROUP [...]   [--dry] [--include-cut]
A job marked `cut` in index.json is skipped when only its group is named, unless --include-cut (extension steps: `ext1_d64 --include-cut`).  A name is a job (main_03) or a group (primary, main, mup, mup_lr, lrmult, etalam, plateau, interv, probe).  Output goes to results/<job>.jsonl; a job that
was ended by the host's time limit is simply started again: the runner resumes from its checkpoints and finished runs.
"""
import json, os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def running_notes():
    st = json.loads(subprocess.run(["ht-resource", "status"], capture_output=True, text=True).stdout)
    return {r["note"] for r in st["resources"]["local-compute"]["tracked"] if r["state"] in ("running", "queued", "starting", "pending")}


def finished(name, v):
    out = os.path.join(ROOT, v["out"])
    if not os.path.exists(out): return False
    recs = [json.loads(l) for l in open(out)]
    if v.get("kind") == "probe":
        return sum(1 for r in recs if r.get("kind") == "capacity") >= v["n_runs"]
    return len({r["id"] for r in recs}) >= v["n_runs"]


def main():
    args = [a for a in sys.argv[1:] if a not in ("--dry", "--include-cut")]; dry = "--dry" in sys.argv; inc = "--include-cut" in sys.argv
    index = json.load(open(os.path.join(ROOT, "code/specs/jobs/index.json")))
    names = [n for n, v in index.items() if n in args or v["group"] in args]
    busy = running_notes(); started = []
    for n in names:
        v = index[n]
        if v.get("cut") and n not in args and not inc: continue         # cut by a later amendment of the plan: launched only when named
        if n in busy or finished(n, v): continue
        cmd = ["ht-resource", "run", "local-compute", "--cwd", os.path.join(ROOT, "code"), "--note", n, "--cpus", "1", "--memory", "3000", "--",
               "python3", "-u", "-m"] + v["cmd"]
        print(" ".join(cmd) if dry else subprocess.run(cmd, capture_output=True, text=True).stdout.strip(), flush=True)
        started.append(n)
    print("started", len(started), "of", len(names))


if __name__ == "__main__":
    main()
