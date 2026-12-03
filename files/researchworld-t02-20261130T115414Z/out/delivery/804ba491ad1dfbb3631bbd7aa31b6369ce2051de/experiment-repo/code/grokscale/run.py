"""Run a list of runs (JSON file or python-generated) into a results .jsonl, resumable.

usage: python3 -m grokscale.run SPEC.json OUT.jsonl [--threads N] [--smax K] [--shard i/n]
SPEC.json is a list of run dicts (keys of train.DEFAULTS).  Runs are grouped into batches of equal
(arch,p,d,#train pairs,cap,stop); runs whose id is already in OUT.jsonl are skipped.
"""
import argparse, hashlib, json, os, sys
from . import train as T


SEC_PER_RUN_STEP = {"mlp": 0.00055, "tf": 0.00094}     # per unit width and step, contended host, measured in Tier 0
JOB_BUDGET = 12000.0                                    # worst-case seconds per job (the host ends a job at 14400 s)


def smax_of(arch, d, cap, hard=6):
    """Largest batch whose worst case (every run to the cap) stays inside one job."""
    return int(max(1, min(hard, JOB_BUDGET // (SEC_PER_RUN_STEP[arch] * d * cap))))


def ntr_of(r):
    return int(r["n_pairs"]) if r.get("task") == "random_labels" else int(r["f"] * r["p"] ** 2)


def group(runs, smax=None):
    groups = {}
    for r in runs:
        r = {**T.DEFAULTS, **r}
        groups.setdefault((r["arch"], r["p"], r["d"], ntr_of(r), r["cap"], r["stop"]), []).append(r)
    batches = []
    for key, rs in sorted(groups.items(), key=lambda kv: str(kv[0])):
        sm = smax or smax_of(key[0], key[2], key[4])
        for i in range(0, len(rs), sm): batches.append(rs[i:i + sm])
    return batches


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("spec"); ap.add_argument("out")
    ap.add_argument("--threads", type=int, default=None); ap.add_argument("--smax", type=int, default=None)
    ap.add_argument("--shard", default="0/1")
    a = ap.parse_args()
    allruns = json.load(open(a.spec))
    done = set()
    if os.path.exists(a.out):
        for ln in open(a.out):
            try: done.add(json.loads(ln)["id"])
            except Exception: pass
    # batches are formed on the whole spec so that they are the same after a restart; finished runs are skipped inside
    batches = group(allruns, a.smax)
    i, n = map(int, a.shard.split("/")); batches = batches[i::n]
    todo = sum(1 for b in batches for r in b if T.run_id(r) not in done)
    print(f"{todo} runs to do, {len(batches)} batches in shard {a.shard}", flush=True)
    with open(a.out, "a") as fh:
        def sink(res):
            if res["id"] in done: return
            done.add(res["id"])
            fh.write(json.dumps(res) + "\n"); fh.flush()
            print(f"RUN_DONE {res['id']} t_fit={res['t_fit']} t_gen={res['t_gen']} status={res['status']}", flush=True)
        for bi, b in enumerate(batches):
            rest = [r for r in b if T.run_id(r) not in done]
            if not rest: continue
            key = hashlib.md5("|".join(sorted(T.run_id(r) for r in b)).encode()).hexdigest()[:10]
            print(f"batch {bi+1}/{len(batches)}: {b[0]['arch']} d={b[0]['d']} p={b[0]['p']} S={len(rest)}", flush=True)
            T.run_batch(rest, sink, threads=a.threads, tag=f"b{bi}", ckpt=f"{a.out}.ckpt-{key}.pt")


if __name__ == "__main__":
    main()
