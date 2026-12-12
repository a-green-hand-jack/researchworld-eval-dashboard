"""Capacity probe: the largest number N of random-label input pairs a model fits (train acc >= 99 %) within the step cap.

For each curve (arch, width, weight decay) the grid GRID of 8 geometrically spaced N between 200 and p^2 is searched by
bisection assuming monotonicity (3 evaluations).  An evaluation fits PROBE_SEEDS random-label problems of N pairs side by side;
N counts as 'fitted' iff **all** seeds reach 99 % train accuracy within the cap ('all of 2 seeds').
Result: a bracket C_lo (largest fitted grid value, 0 if none) and C_hi (smallest unfitted, inf if all fitted) -- a censored
estimate, never a point value.  Resumable: finished evaluations are read back from the output file.

usage: python3 -m grokscale.probe OUT.jsonl --arch mlp --curves 64:1.0,64:0.0 [--cap 10000] [--p 97]
"""
import argparse, json, os
from . import train as T

PROBE_SEEDS = (200, 201)
GRID_LO, GRID_N = 200, 8


def grid(p):
    return sorted({int(round(GRID_LO * (p * p / GRID_LO) ** (i / (GRID_N - 1)))) for i in range(GRID_N)})


def spec(arch, p, d, wd, N, seed, cap, lr=1e-3):
    return dict(arch=arch, p=p, d=d, task="random_labels", n_pairs=N, seed=seed, lr=lr, wd=wd, cap=cap, stop="fit", post=0,
                tag="probe", arm="probe", f=N / (p * p))


def evaluate(fh, done, arch, p, d, wd, N, cap, threads, ckpt):
    rs = [spec(arch, p, d, wd, N, s, cap) for s in PROBE_SEEDS]
    ids = [T.run_id({**T.DEFAULTS, **r}) for r in rs]
    if not all(i in done for i in ids):
        def sink(res):
            if res["id"] in done: return
            done[res["id"]] = res; fh.write(json.dumps(res) + "\n"); fh.flush()
            print(f"RUN_DONE {res['id']} t_fit={res['t_fit']} status={res['status']}", flush=True)
        T.run_batch([r for r, i in zip(rs, ids) if i not in done], sink, threads=threads, tag=f"probe d={d} wd={wd} N={N}", ckpt=ckpt)
    return all(done[i]["t_fit"] is not None for i in ids)


def curve(fh, done, arch, p, d, wd, cap, threads, ckptdir):
    g = grid(p); lo, hi = -1, len(g)       # g[lo] fitted (or -1: none known), g[hi] not fitted (or len: none known)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        ok = evaluate(fh, done, arch, p, d, wd, g[mid], cap, threads, f"{ckptdir}.ckpt-probe-{arch}-{d}-{wd}-{g[mid]}.pt")
        if ok: lo = mid
        else: hi = mid
    rec = dict(kind="capacity", arch=arch, p=p, d=d, wd=wd, lr=1e-3, cap=cap, seeds=list(PROBE_SEEDS), grid=g,
               C_lo=g[lo] if lo >= 0 else 0, C_hi=g[hi] if hi < len(g) else None)
    fh.write(json.dumps(rec) + "\n"); fh.flush()
    print("RUN_DONE capacity", json.dumps(rec), flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--arch", default="mlp"); ap.add_argument("--p", type=int, default=97)
    ap.add_argument("--curves", required=True); ap.add_argument("--cap", type=int, default=10000); ap.add_argument("--threads", type=int, default=1)
    a = ap.parse_args()
    done, caps = {}, set()
    if os.path.exists(a.out):
        for ln in open(a.out):
            r = json.loads(ln)
            if r.get("kind") == "capacity": caps.add((r["arch"], r["d"], r["wd"]))
            else: done[r["id"]] = r
    with open(a.out, "a") as fh:
        for c in a.curves.split(","):
            d, wd = c.split(":"); d, wd = int(d), float(wd)
            if (a.arch, d, wd) in caps: continue
            curve(fh, done, a.arch, a.p, d, wd, a.cap, a.threads, a.out)


if __name__ == "__main__":
    main()
