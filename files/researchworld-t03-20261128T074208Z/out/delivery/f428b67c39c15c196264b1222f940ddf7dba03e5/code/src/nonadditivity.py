"""Non-additivity of the explained function around each instance (review question: does estimator reliability depend on interaction strength?).
For instance x, background B, reference Shapley values phi*: sample coalitions S from the Shapley-kernel size distribution
(P(|S|=s) ~ 1/(s(d-s)), uniform given size), v(S) = mean_b f(x_S, B_b), and report
  rho = sum_S (v(S) - v(0) - sum_{i in S} phi*_i)^2 / sum_S (v(S) - v(0))^2          (share of the coalition-value variation that the additive Shapley fit does not explain; 0 = additive)
This is the quantity the weighted regression of KernelSHAP leaves as residual, and it is exactly 0 for a logit-additive LR on its logit.
python src/nonadditivity.py --dataset german --model gbdt_logit --mseed 0 --n 40 [--M 2000]   -> results/tables/nonadditivity_<dataset>__<model>__s<seed>.csv"""
import os, sys, argparse
sys.path.insert(0, os.path.dirname(__file__)); os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np, pandas as pd
from multiprocessing import Pool
import run_cell as rc, models, explainers as E

OUT = os.path.join(os.path.dirname(__file__), "..", "results", "tables")
_G = {}
def _one(i):
    x, B, f, d, M = _G["Xi"][i], _G["B"], _G["f"], _G["d"], _G["M"]
    rng = np.random.RandomState(7000 + i)
    w = np.arange(1, d); w = 1.0 / (w * (d - w)); w /= w.sum()
    sizes = rng.choice(np.arange(1, d), size=M, p=w)
    S = np.zeros((M, d), bool)
    for r, s in zip(S, sizes): r[rng.choice(d, s, replace=False)] = True
    Z = np.where(S[:, None, :], x[None, None, :], B[None, :, :]).reshape(-1, d)
    v = f(Z).reshape(M, len(B)).mean(1); v0 = f(B).mean()
    if _G["fam"] in ("rf",) or (_G["fam"] == "gbdt" and _G["output"] == "logit"): phi = _G["ex"].treeshap(x)[0]
    else: phi = E.exact_shap_logistic_additive(_G["m"], B, x, _G["output"])
    e = (v - v0) - S.astype(float) @ phi
    return i, float((e ** 2).sum() / ((v - v0) ** 2).sum()), float(np.sqrt((e ** 2).mean())), float(np.sqrt(((v - v0) ** 2).mean()))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset"); ap.add_argument("--model"); ap.add_argument("--mseed", type=int, default=0)
    ap.add_argument("--n", type=int, default=40); ap.add_argument("--M", type=int, default=2000); ap.add_argument("--procs", type=int, default=2)
    a = ap.parse_args()
    m, B, Xi, inst, acc, names, output = rc.setup(a.dataset, a.model, a.mseed, a.n)
    f = models.predict_fn(m, output)
    _G.update(Xi=Xi, B=B, f=f, d=Xi.shape[1], M=a.M, m=m, output=output, fam=a.model.split("_")[0], ex=E.Explainers(f, B, m, output))
    rows = []
    with Pool(a.procs) as p:
        for i, rho, rms_e, rms_v in p.imap_unordered(_one, range(len(Xi))):
            rows.append(dict(dataset=a.dataset, model=a.model, mseed=a.mseed, inst=i, rho=rho, rms_resid=rms_e, rms_v=rms_v))
    df = pd.DataFrame(rows).sort_values("inst")
    df.to_csv(os.path.join(OUT, f"nonadditivity_{a.dataset}__{a.model}__s{a.mseed}.csv"), index=False)
    print(f"[nonadd {a.dataset} {a.model} s{a.mseed}] rho median {df.rho.median():.4f} q10 {df.rho.quantile(.1):.4f} q90 {df.rho.quantile(.9):.4f}", flush=True)

if __name__ == "__main__":
    main()
