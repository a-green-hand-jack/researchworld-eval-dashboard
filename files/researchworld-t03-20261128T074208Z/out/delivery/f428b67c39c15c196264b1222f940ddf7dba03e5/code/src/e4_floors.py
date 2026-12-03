"""E4: accepted-variation floors. For fixed instances, exact/TreeSHAP phi* under (a) S model retrains (80% subsample + init seed,
fixed background) and (b) K background resamples (fixed model s=0). python src/e4_floors.py german rf 50 10 10"""
import os, sys, time
sys.path.insert(0, os.path.dirname(__file__)); os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np
from multiprocessing import Pool
import run_cell as rc, models, explainers as E

OUT = os.path.join(os.path.dirname(__file__), "..", "results", "e4")
_G = {}
def _ref(i):
    x = _G["Xi"][i]
    if _G["method"] == "exact_lr": return E.exact_shap_logistic_additive(_G["m"], _G["B"], x, _G["output"])
    return _G["ex"].run(_G["method"], x, None, 0)[0]

def refs(dataset, model, mseed, n, bgseed, procs):
    m, B, Xi, inst, acc, names, output = rc.setup(dataset, model, mseed, n, bgseed)
    fam = model.split("_")[0]
    method = "treeshap" if fam in ("rf", "gbdt") else ("exact_lr" if fam == "lr" else "exact")
    _G.update(m=m, B=B, Xi=Xi, output=output, method=method, ex=E.Explainers(models.predict_fn(m, output), B, m, output))
    with Pool(procs) as p: out = p.map(_ref, range(len(Xi)))
    return np.array(out), acc

def main():
    dataset, model, n, S, K = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    procs = int(os.environ.get("PROCS", 2)); t0 = time.time()
    rt, acc = zip(*[refs(dataset, model, s, n, None, procs) for s in range(S)])
    bg = [refs(dataset, model, 0, n, k, procs)[0] for k in range(K)]
    os.makedirs(OUT, exist_ok=True)
    np.savez_compressed(os.path.join(OUT, f"{dataset}__{model}.npz"), retrain=np.array(rt), acc=np.array(acc), background=np.array(bg), n=n)
    print(f"[e4 {dataset} {model}] done {time.time()-t0:.0f}s acc {np.round(acc,3)}", flush=True)

if __name__ == "__main__":
    main()
