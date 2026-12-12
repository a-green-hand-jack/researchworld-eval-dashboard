"""Known-answer and null tests. Run: python -m tests.test_known  (from /work/code). Output saved to results/tests.log"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np, pandas as pd
from gate import dgp, runner

import shutil; OUT = "/tmp/gate_tests"; shutil.rmtree(OUT, ignore_errors=True)
runner.OUT = OUT


def run(name, spec, designs, dgps, R, **kw):
    job = dict(name=name, spec=spec, designs=designs, dgps=dgps, R=R, **kw)
    runner.run_world(job)
    df = pd.read_csv(f"{OUT}/{name}.csv.gz"); m = json.load(open(f"{OUT}/{name}.meta.json"))
    df["tau"] = df.dgp.map(lambda j: m["taus"][j]); df["err"] = df.est - df.tau
    return df, m


res = {}
base = dict(graph=dict(kind="sbm", n=3000, deg=12, k=15, phi=0.8), seed=5, sigma=0.0, icc=0.0, het=0.0, base_sd=0.0)
# 1. noise-free exactness: matched model reproduces tau to 1e-8
dg = [("lin_frac", 1.0, 0), ("lin_count", 1.0, 0), ("twohop", 1.0, 0)]
df, m = run("t1", base, [dict(kind="bernoulli", p=.5), dict(kind="cluster", p=.5)], dg, 5)
mx = {}
for (j, est) in [(0, "frac"), (1, "count"), (2, "hop2"), (0, "hop2"), (0, "fracdeg"), (1, "fracdeg")]:
    s = df[(df.dgp == j) & (df.estimator == est)]
    mx[f"dgp{j}_{est}"] = float(s.err.abs().max())
res["noise_free_max_abs_err"] = mx
# lin_count: fracdeg has no count term, so should NOT be exact unless degrees constant -> expect >1e-3
# 2. null: r=0 -> frac unbiased, mean err ~ 0 within MC error; and variance formula (H1)
sp2 = dict(graph=dict(kind="er", n=4000, deg=20), seed=7, sigma=1.0, icc=0.0, het=0.0, base_sd=0.0)
df, m = run("t2", sp2, [dict(kind="bernoulli", p=.5)], [("lin_frac", 0.0, 0), ("lin_frac", 1.0, 0)], 1500)
f = df[(df.estimator == "frac")]
out = {}
for j in [0, 1]:
    s = f[f.dgp == j]
    out[f"dgp{j}"] = dict(bias=float(s.err.mean()), bias_se=float(s.err.std() / np.sqrt(len(s))), sd=float(s.err.std()),
                          cover_hc=float((s.err.abs() <= 1.96 * s.se_hc).mean()), cover_cl=float((s.err.abs() <= 1.96 * s.se_cl).mean()),
                          mean_se_hc=float(s.se_hc.mean()), mean_lev_se=float((s.sd_res * np.sqrt(s.lev)).mean()))
n = m["n"]; dH = m["harmonic_degree"]
out["theory_sd_(1+dH)/(npq)"] = float(np.sqrt(1.0 * (1 + dH) / (n * 0.25)))
out["dH"] = dH
res["null_and_variance_formula"] = out
# 3. HT/Hajek under cluster design is consistent for lin_frac-type exposure (1-hop, correct graph) in a high-cluster-quality graph
sp3 = dict(graph=dict(kind="sbm", n=3000, deg=10, k=100, phi=0.95), seed=3, sigma=0.5, icc=0.0, het=0.0)
df, m = run("t3", sp3, [dict(kind="cluster", p=.5)], [("lin_frac", 1.0, 0)], 300)
s = df[df.estimator == "hajek"]
res["hajek_cluster_lin_frac"] = dict(bias=float(s.err.mean()), se=float(s.err.std() / np.sqrt(s.err.notna().sum())), n_nan=int(s.err.isna().sum()), tau=m["taus"][0])
print(json.dumps(res, indent=1))
os.makedirs("/work/results", exist_ok=True)
json.dump(res, open("/work/results/tests.json", "w"), indent=1)
