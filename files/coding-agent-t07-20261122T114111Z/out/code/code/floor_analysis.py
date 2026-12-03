"""Variance floor of design-unbiased control-variate estimators with an (almost) oracle predictor.
For splits 0-2 of each benchmark (rand and top protocols): fit IRT on the sources, estimate each target's ability from ALL N items,
and compute floor = sqrt( S^2_resid / S^2_y ) = the MAE ratio (to the random mean, same n, ignoring the shared (1-n/N) factor)
that the difference estimator with this predictor would attain in expectation. Estimate (not exact): the predictor uses all of the target's items."""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd, multiprocessing as mp
import bp
from scipy.special import expit

def job(a):
    bench, scheme, split = a
    bid = bp.BENCHES.index(bench)
    Y, names, _ = bp.load_bench(bench)
    src, tgt = bp.make_split(Y, names, scheme, split, bid)
    cfg = bp.CFG
    irt = bp.fit_irt(Y[src], cfg["d"], cfg["lam_a"], cfg["lam_b"], cfg["lam_theta"], seed=1000 * bid + split)
    Yt = Y[tgt]
    th = bp.map_theta(irt["A"], irt["b"], Yt, cfg["lam_t"])
    P = bp.pred_all(th, irt["A"], irt["b"])
    r = Yt - P
    s2res = ((r - r.mean(1, keepdims=True)) ** 2).mean(1)
    s2y = Yt.var(1)
    # model-based expected Bernoulli variance (no use of y): mean p(1-p)
    bern = (P * (1 - P)).mean(1)
    return dict(bench=bench, scheme=scheme, split=split, floor=float(np.exp(np.mean(np.log(np.sqrt(s2res / s2y))))),
                floor_model=float(np.exp(np.mean(np.log(np.sqrt(bern / s2y))))), bias=float(r.mean()), ntgt=len(tgt))

if __name__ == "__main__":
    jobs = [(b, s, sp) for b in bp.BENCHES for s in ("rand", "top") for sp in (0, 1, 2)]
    with mp.Pool(4) as p:
        rows = p.map(job, jobs, chunksize=1)
    df = pd.DataFrame(rows); df.to_csv("/work/results/floor.csv", index=False)
    print(df.round(3).to_string())
    print(df.groupby(["scheme", "split"])[["floor", "floor_model"]].apply(lambda g: np.exp(np.log(g).mean())))
