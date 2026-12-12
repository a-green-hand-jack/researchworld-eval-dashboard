import sys, time, numpy as np
sys.path.insert(0, "/work/code")
from simlib import *
# unit tests of conditional inference: with m=1-like and large separation it should reduce to Wald
rng = np.random.default_rng(0)
X = np.array([0.9, 0.1, 0.1]); S = np.eye(3) * 0.01
print("sep cond CI", cond_inference(X, S, 0), "wald", 0.9 - 0.196, 0.9 + 0.196)
# exchangeable null: coverage of conditional CI for theta_j (selected = argmax), iid
cov = []; bias = []; cov_w = []
for _ in range(2000):
    X = rng.normal(0, 0.1, 10); j = X.argmax(); lo, hi, med = cond_inference(X, np.eye(10) * 0.01, j)
    cov.append(lo <= 0 <= hi); bias.append(med); cov_w.append(abs(X[j]) <= 0.196)
print("null: cond cover", np.mean(cov), "naive wald cover", np.mean(cov_w), "median-unbiased mean", np.mean(bias))
# synthetic world: a quick replicate cell
w = SynthWorld(K=90, tau=0.1, se=0.3)
print("theta range", w.theta.min(), w.theta.max())
t = time.time(); recs = run_cell(w, 100, 90, "grid", 200, 1); print("grid secs/rep", (time.time() - t) / 200)
for k in ["m5c", "m0", "m1_0.2", "m1_0.5", "m2", "m3", "m4", "m5", "m6"]:
    print(k, {a: round(b, 4) for a, b in summarize(recs, k).items()})
t = time.time(); recs = run_cell(w, 100, 90, "sh", 50, 1, do_cond=False); print("sh secs/rep", (time.time() - t) / 50)
t = time.time(); recs = run_cell(w, 100, 90, "coord", 50, 1, do_cond=False); print("coord secs/rep", (time.time() - t) / 50)
