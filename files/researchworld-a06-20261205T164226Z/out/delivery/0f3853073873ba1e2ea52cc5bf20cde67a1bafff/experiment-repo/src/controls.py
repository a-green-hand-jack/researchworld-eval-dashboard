"""E4 controls. Negative: K=1 (no selection) -> naive bias 0 and nominal coverage; null pool (all configs equal): protocols' coverage of the deployed config.
Positive: iid Gaussian-mean configs with known SE: naive gap is compared with the Gaussian value SE*E[max of K iid N(0,1)], an approximation: measured gap / Gaussian value is 0.97-1.033 over the 12 rows (above 1 for K>=8 because of the binomial skew and the k/n lattice; 6 of 12 rows lie beyond 2.5 MC SEs, all above), so the agreement is within 3.3 %, not within MC error."""
import sys, json, numpy as np, pandas as pd
sys.path.insert(0, "/hutian/repo/src")
from synth import make_pool
from experiment import run_cell, exp_max_normal
import searches as sr, protocols as pr

def positive_control(rng, K=16, n=200, p=0.3, nrep=4000):
    """configs with independent Bernoulli(p) outcomes, truth p exactly: gap should be ~ SE*E[max_K] (normal approx) up to skew."""
    gaps = []
    for _ in range(nrep):
        X = (rng.random((K, n)) < p).astype(float)
        m = X.mean(1); gaps.append(m.max() - p)
    se = np.sqrt(p * (1 - p) / n)
    g = np.array(gaps)
    return dict(K=K, n=n, p=p, n_reps=nrep, gap_mean=g.mean(), gap_se=g.std() / np.sqrt(nrep), gaussian_prediction=se * exp_max_normal(K))

if __name__ == "__main__":
    rng = np.random.default_rng(11)
    out = dict(positive=[positive_control(rng, K, n) for K in (2, 8, 32, 128) for n in (50, 200, 800)])
    U, T = make_pool(rng, Kp=64, N_search=6000, tau=0.0, rank=0, se=0.5)
    neg = []
    for K in (1, 2, 32):
        df = run_cell(U, T, rng, n=200, K=K, procedure="random", nrep=1000, protos=("naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "holdout"))
        g = df.groupby("protocol").agg(bias=("err", "mean"), cov2=("cover2", "mean"), cov1=("cover1", "mean"), n_reps=("rep", "nunique")).reset_index(); g["K"] = K; neg.append(g)
    out["null_pool"] = pd.concat(neg).round(4).to_dict("records")
    json.dump(out, open("/hutian/repo/results/controls.json", "w"), indent=1, default=float)
    print(pd.DataFrame(out["positive"]).round(4).to_string()); print(pd.DataFrame(out["null_pool"]).to_string())
