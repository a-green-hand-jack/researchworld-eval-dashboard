"""E10: light-tailed reference for the ratio k_fo/(z sqrt n) (experiment-repo#7, release review finding 3).
For each supported pair claim of a dataset (rows of results/e2/<dataset>__<adv>.csv with p_boot >= 0.95 and z > 0) the vote-level first-order
influences on the margin are rebuilt exactly as `Instance.first_order_k` uses them: every vote of a source cell (pair, outcome) has the
influence of the adversary's best move from that cell (removal: one move; relabelling: the better of the two other outcomes), v_i = first-order
decrease of the margin. The claim's budget is the smallest k whose k largest positive influences sum to the margin (`kfo`, recomputed here and
checked against the E2 table). Reference: the same n votes with i.i.d. influences from a light-tailed law with the claim's own mean and variance
(over all n votes), the adversary taking the k largest positive ones in expectation (large-n limit): Gaussian, and Laplace as a mildly heavier
sensitivity check. k_ref solves  n(mu q + sigma phi(Phi^-1(1-q))) = margin  (Gaussian),  q = k/n.
usage: PYTHONPATH=code python3 code/scripts/e10_light_tail.py --dataset DS --adv remove|flip [--out results/e10]"""
import argparse, os
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.optimize import brentq
from fliplib import flip, claims, registry

ap = argparse.ArgumentParser()
ap.add_argument("--dataset", required=True)
ap.add_argument("--adv", required=True)
ap.add_argument("--lam", type=float, default=0.1)
ap.add_argument("--e2", default="results/e2")
ap.add_argument("--out", default="results/e10")
a = ap.parse_args()


def k_gauss(n, g, mu, sg):
    """k such that the expected sum of the k largest of n N(mu, sg^2) influences equals g (inf if never reached)."""
    h = lambda t: n * (mu * norm.sf(t) + sg * norm.pdf(t)) - g
    t0 = max(-mu / sg, -8.0)           # beyond this the next vote has non-positive influence
    if h(t0) < 0:
        return np.inf
    t = brentq(h, t0, 40.0) if h(40.0) < 0 else 40.0
    return n * norm.sf(t)


def k_laplace(n, g, mu, sg):
    b = sg / np.sqrt(2.0)
    # y = threshold - mu; expected sum of the influences above the threshold: n (mu q(y) + e^{-|y|/b}(|y|+b)/2), q the tail share
    def q(y): return 0.5 * np.exp(-y / b) if y >= 0 else 1 - 0.5 * np.exp(y / b)
    def h(y): return n * (mu * q(y) + 0.5 * np.exp(-abs(y) / b) * (abs(y) + b)) - g
    y0 = -mu                            # threshold where the influence itself is zero
    if h(y0) < 0:
        return np.inf
    y = brentq(h, y0, y0 + 60 * b) if h(y0 + 60 * b) < 0 else y0 + 60 * b
    return n * q(y)


v = registry.get(a.dataset)
d, C, M = v.design()
n = int(C.sum())
inst = flip.Instance(d, C, a.lam, a.adv)
tag = a.dataset.replace(":", "_")
e2 = pd.read_csv(f"{a.e2}/{tag}__{a.adv}.csv", keep_default_na=False, na_values=[""])
e2 = e2[(e2.type == "pair") & (e2.p_boot >= 0.95) & (e2.z > 0)]
cap = inst.cap
use = cap > 0
rows = []
for _, r in e2.iterrows():
    cl = claims.make_claim(dict(type="pair", A=int(r.A), B=int(r.B)))
    beta, g, val = inst.state(np.zeros(inst.M), cl)
    best = np.full(3 * d.G, -np.inf)
    np.maximum.at(best, inst.msrc, val)
    x, w = best[use], cap[use]
    mu = float((w * x).sum() / n)
    sg = float(np.sqrt((w * (x - mu) ** 2).sum() / n))
    kurt = float((w * (x - mu) ** 4).sum() / n / sg ** 4 - 3) if sg > 0 else np.nan
    kfo, _ = inst.first_order_k(cl)
    rows.append(dict(dataset=a.dataset, adv=a.adv, A=int(r.A), B=int(r.B), n=n, margin=float(g), z=r.z, k_star=r.kstar, kfo_e2=r.kfo, kfo=kfo,
                     mu=mu, sigma=sg, excess_kurtosis=kurt, k_gauss=k_gauss(n, g, mu, sg), k_laplace=k_laplace(n, g, mu, sg)))
df = pd.DataFrame(rows)
os.makedirs(a.out, exist_ok=True)
df.to_csv(f"{a.out}/{tag}__{a.adv}.csv", index=False)
bad = (df.kfo - df.kfo_e2).abs().div(df.kfo_e2.abs().clip(lower=1)).max() if len(df) else 0
print(f"{a.dataset} {a.adv}: {len(df)} claims; max rel. diff kfo vs E2 table {bad:.2e}", flush=True)
