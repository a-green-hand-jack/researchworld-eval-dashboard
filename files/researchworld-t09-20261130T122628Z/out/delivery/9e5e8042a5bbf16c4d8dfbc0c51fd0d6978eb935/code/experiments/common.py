"""Shared driver: a grid is a list of cell dicts; part i of K takes cells[i::K]; writes results/<exp>/part_i.csv
(metrics rows, one per estimator) and part_i.npz (per-replicate tau_hat, tau1_hat, tau0_hat and SEs)."""
import argparse, json, os, sys, time
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from gatesim.runner import Cache, run_cell, summarise

ROOT = os.path.join(os.path.dirname(__file__), "..")
# results directory: $GATESIM_RESULTS, else <root>/results, else (delivered layout code/ + results/) <root>/../results
RESULTS = os.environ.get("GATESIM_RESULTS") or (os.path.join(ROOT, "results") if os.path.isdir(os.path.join(ROOT, "results")) else os.path.join(ROOT, "..", "results"))


def flat(cfg, prefix=""):
    out = {}
    for k, v in cfg.items():
        if isinstance(v, dict):
            out.update(flat(v, prefix + k + "_"))
        else:
            out[prefix + k] = v
    return out


def main(exp, make_cells, estimators, want_se=True, boot=None, store_raw=True):
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", type=int, default=0)
    ap.add_argument("--nparts", type=int, default=1)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--count", action="store_true")
    a = ap.parse_args()
    cells = make_cells()
    if a.count:
        print(len(cells)); return
    per = -(-len(cells) // a.nparts)  # contiguous chunks keep cells of one graph together
    mine = list(enumerate(cells))[a.part * per:(a.part + 1) * per][: a.limit]
    outdir = os.path.join(RESULTS, exp)
    os.makedirs(outdir, exist_ok=True)
    cache = Cache()
    rows, raw = [], {}
    t0 = time.time()
    for j, (ci, cfg) in enumerate(mine):
        ests = cfg.pop("_estimators", estimators)
        res = run_cell(cfg, cache, estimators=ests, want_se=want_se, boot=boot)
        for r in summarise(res, cfg):
            rows.append(dict(cell=ci, **flat(cfg), **r))
        if store_raw:
            for e, d in res["est"].items():
                for k in ("tau", "tau1", "tau0", "se_hc", "se_cl"):
                    if k in d:
                        raw[f"{ci}|{e}|{k}"] = d[k].astype(np.float32)
        if j % 10 == 0:
            print(f"HUTIAN_WAKE: {exp} part {a.part}: {j+1}/{len(mine)} cells, {time.time()-t0:.0f}s" if j == len(mine) - 1 else f"{exp} part {a.part}: {j+1}/{len(mine)} cells {time.time()-t0:.0f}s", flush=True)
        if j % 25 == 24:  # checkpoint the metrics so a crash or a time limit does not lose the whole part
            pd.DataFrame(rows).to_csv(os.path.join(outdir, f"part_{a.part}.partial.csv"), index=False)
        if len(cache.graph) > 6:  # bound memory
            cache.graph.clear(); cache.pi.clear(); cache.clus.clear()
    pd.DataFrame(rows).to_csv(os.path.join(outdir, f"part_{a.part}.csv"), index=False)
    if store_raw:
        np.savez_compressed(os.path.join(outdir, f"part_{a.part}.npz"), **raw)
    if os.path.exists(os.path.join(outdir, f"part_{a.part}.partial.csv")):
        os.remove(os.path.join(outdir, f"part_{a.part}.partial.csv"))
    print(f"DONE {exp} part {a.part}: {len(mine)} cells in {time.time()-t0:.0f}s", flush=True)
