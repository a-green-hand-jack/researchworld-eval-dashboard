"""Exact reference attributions (phi*) for a cell, stored apart from the estimator runs so they can be strengthened without
re-running the estimators: results/refs/<cell>.npz with ref [n, d]. Methods: exact (black-box enumeration), exact_lr
(additive-logit shortcut, same function), treeshap (interventional TreeSHAP).
python src/make_refs.py --dataset german --model lr --mseed 0 --n 100 --method exact_lr --tag v1"""
import os, sys, time, argparse
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from multiprocessing import Pool
import run_cell as rc, models, explainers as E

OUT = os.path.join(os.path.dirname(__file__), "..", "results", "refs")
_G = {}
def _one(i):
    x = _G["Xi"][i]
    if _G["method"] == "exact_lr":
        return i, E.exact_shap_logistic_additive(_G["m"], _G["B"], x, _G["output"])
    return i, _G["ex"].run(_G["method"], x, None, 0)[0]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n", type=int, default=100); ap.add_argument("--method"); ap.add_argument("--tag", default="v1")
    ap.add_argument("--procs", type=int, default=2)
    a = ap.parse_args()
    m, B, Xi, inst, acc, names, output = rc.setup(a.dataset, a.model, a.mseed, a.n)
    _G.update(m=m, B=B, Xi=Xi, output=output, method=a.method, ex=E.Explainers(models.predict_fn(m, output), B, m, output))
    t0 = time.time(); ref = np.zeros((len(Xi), Xi.shape[1]))
    with Pool(a.procs) as p:
        for i, r in p.imap_unordered(_one, range(len(Xi))): ref[i] = r
    os.makedirs(OUT, exist_ok=True)
    name = f"{a.tag}__{a.dataset}__{a.model}__s{a.mseed}"
    np.savez_compressed(os.path.join(OUT, name + ".npz"), ref=ref, instances=inst, method=a.method, n=len(Xi), wall_s=time.time() - t0,
                        pred=models.predict_fn(m, output)(Xi), base=models.predict_fn(m, output)(B).mean())
    print(f"[{name}] refs {a.method} n={len(Xi)} wall {time.time()-t0:.0f}s additivity err {np.abs(ref.sum(1)-(models.predict_fn(m, output)(Xi)-models.predict_fn(m, output)(B).mean())).max():.2e}", flush=True)

if __name__ == "__main__":
    main()
