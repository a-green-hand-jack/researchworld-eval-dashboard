"""Generic job runner. Usage: python run_grid.py <experiment> [--workers N] [--limit K]
Experiments are defined in experiments.py (function returning a list of cfg dicts).
Results are appended to results/<experiment>.jsonl, one run per line; finished keys are skipped (resume)."""
import argparse, json, os, sys, time, hashlib
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import experiments
from grok import run_one, CODE_REV

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def key_of(cfg):
    return hashlib.md5(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:16]


def work(cfg):
    r = run_one(cfg)
    r["key"] = key_of(cfg)
    return r


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("exp")
    ap.add_argument("--workers", type=int, default=36)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(RES, exist_ok=True)
    out = os.path.join(RES, a.exp + ".jsonl")
    done = set()
    if os.path.exists(out):
        for line in open(out):
            try:
                done.add(json.loads(line)["key"])
            except Exception:
                pass
    cfgs = [c for c in getattr(experiments, a.exp)() if key_of(c) not in done]
    # longest first (critical path): cost ~ n_train * width^~1.2 * steps
    cfgs.sort(key=lambda c: -(c["n_train"] * (c["d"] ** 1.2 + 200) * c["steps"]))
    if a.limit:
        cfgs = cfgs[:a.limit]
    print(f"{a.exp}: {len(done)} done, {len(cfgs)} to run, rev {CODE_REV}", flush=True)
    t0 = time.time()
    with Pool(a.workers) as pool, open(out, "a") as f:
        for i, r in enumerate(pool.imap_unordered(work, cfgs, chunksize=1)):
            f.write(json.dumps(r) + "\n"); f.flush()
            c = r["cfg"]
            print(f"[{i+1}/{len(cfgs)} {time.time()-t0:.0f}s] {c['arch']} d={c['d']} n={c['n_train']} wd={c['wd']} lr={c['lr']} N={r['n_params']} "
                  f"Ttr={r['T_train']} Tva={r['T_val']} fin={r['final_train_acc']:.2f}/{r['final_val_acc']:.2f} wall={r['wall']:.0f}s", flush=True)
