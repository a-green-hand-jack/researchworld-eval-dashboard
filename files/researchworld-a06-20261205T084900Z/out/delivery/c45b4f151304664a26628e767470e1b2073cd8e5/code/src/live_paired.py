"""Paired intervals for the live arm (E9) that include the sampling noise of the 300 truth questions.
Inputs: results/real/live/*.json + *_trace.npz (reported scores, search sets, traces) and the truth-block correctness vectors written by live_tbvec.py
(tuned = the delivered config of each run, base = the untuned baseline instruction; the same 300 questions for all). Per run s:
  fresh_gain_s = mean over the truth questions of (tuned_s - base)   (paired by question);  reported_gain_s = reported_R0_s - base_reported_s (both on S_s);
  excess_s = reported_gain_s - fresh_gain_s  (= the optimism of the lift; Delta_s minus the baseline's own reported-minus-fresh).
Intervals per n: `t_*` = t interval over the 10 seeds (conditional on this truth block: the baseline and the truth questions are fixed);
`boot_*` = two-way percentile bootstrap (4000 draws): seeds resampled with replacement AND the 300 truth questions resampled with replacement (the same question
resample for every seed), which adds the truth-block sampling noise; reported_gain has no truth-block component. Usage: live_paired.py LIVEDIR TBVEC_DIR OUT.csv"""
import sys, glob, json, numpy as np, pandas as pd
from scipy.stats import t as tdist
live, tbd, out = sys.argv[1:4]
base = np.load(f"{tbd}/base.npy"); rows = []
for n in (60, 120):
    U, rep, brep = [], [], []
    for s in range(10):
        tag = f"live_n{n}_seed{s}"; r = json.load(open(f"{live}/{tag}.json"))
        U.append(np.load(f"{tbd}/{tag}.npy")); rep.append(r["reported_R0"]); brep.append(r["base_reported"])
    U = np.array(U); rep = np.array(rep); brep = np.array(brep)
    D = U - base[None, :]                              # per seed, per truth question paired difference
    rg = rep - brep; fg = D.mean(1); ex = rg - fg; dl = rep - U.mean(1)
    rng = np.random.default_rng(n); B = 4000
    bs = {k: [] for k in ["reported_gain", "fresh_gain", "excess", "delta"]}
    for _ in range(B):
        si = rng.integers(0, 10, 10); qi = rng.integers(0, D.shape[1], D.shape[1])
        f = D[si][:, qi].mean(1); r_ = rg[si]; d_ = rep[si] - U[si][:, qi].mean(1)
        bs["reported_gain"].append(r_.mean()); bs["fresh_gain"].append(f.mean()); bs["excess"].append((r_ - f).mean()); bs["delta"].append(d_.mean())
    for k, v in [("reported_gain", rg), ("fresh_gain", fg), ("excess", ex), ("delta", dl)]:
        m = v.mean(); h = tdist.ppf(0.975, 9) * v.std(ddof=1) / np.sqrt(10)
        rows.append(dict(n=n, quantity=k, mean=m, sd_over_seeds=v.std(ddof=1), n_seeds=10, t_lo=m - h, t_hi=m + h, boot_lo=np.percentile(bs[k], 2.5), boot_hi=np.percentile(bs[k], 97.5),
                         truth_questions=D.shape[1], baseline_fresh=float(base.mean())))
pd.DataFrame(rows).to_csv(out, index=False); print(pd.DataFrame(rows).round(4).to_string())
