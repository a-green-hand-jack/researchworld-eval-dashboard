"""Known-truth check of analysis/pass1.py: simulate runs.csv-like tables from the generative model (power.py), run the pipeline, report recovery.
usage: python -m analysis.synth_check [--reps 20]  (writes results/power/synth_check.csv)"""
import argparse, subprocess, json, os, tempfile
import numpy as np, pandas as pd
from scipy.special import expit
from grok.manifests import MAIN_D, MAIN_F, main_mask

def make(seed, beta=1.0, gamma=1.0, a=None, c=None, w_e=0.15, w_m=0.1, S=6, p=53):
    rng = np.random.default_rng(seed)
    c = np.log(900) - gamma * np.log(16) if c is None else c            # M(16) = 900
    dm_of_n = lambda n: np.exp((np.log(n) - c) / gamma)                # d_mem(n)
    a = np.log(1.0) if a is None else a                                # d_edge = d_mem(n)^(r) * ...: with beta = 1/gamma*r;  a set so d_edge(1404) = 45
    a = np.log(45) - beta * np.log(1404)
    rows = []
    for d in MAIN_D:
        for f in MAIN_F:
            if not main_mask(d, f): continue
            n = round(f * p * p)
            pD = expit((np.log(d) - a - beta * np.log(n)) / w_e)
            for s in range(S):
                D = rng.random() < pD
                tt = 600.0; delayed = D
                tv = tt * (15 + 10 * rng.random()) if D else tt * (0.8 + 0.4 * rng.random())
                cens = tv > 20000
                rows.append(dict(label="real", phase="main1", p=p, parametrization="standard", d_model=d, n_train=n, train_frac=f, seed=s,
                                 D95_theta10=float(D), val95_censored=bool(cens), t_train99=tt, t_val95=np.nan if cens else tv, ended_step=20000 if cens else int(1.25 * tv),
                                 at_resolution_limit=False, regime95="R3" if D else "R2"))
    for d in (8, 11, 16, 23, 32, 45, 64):
        for n in (300, 420, 600, 840, 1200, 1700, 2400):
            pf = expit((c + gamma * np.log(d) - np.log(n)) / w_m)
            for s in range(S):
                rows.append(dict(label="random", phase="main1", p=p, parametrization="standard", d_model=d, n_train=n, seed=s, fits=bool(rng.random() < pf), lr=3e-3, wd=1.0, step_budget=30000, run_id=f"x{d}_{n}_{s}"))
    return pd.DataFrame(rows), dm_of_n

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--reps", type=int, default=20); ap.add_argument("--boot", type=int, default=300); a = ap.parse_args()
    out = []
    for gamma, beta_mult in ((1.0, 1.0), (1.0, 0.5), (1.5, 1.0)):
        for rep in range(a.reps):
            beta = beta_mult / gamma   # r_true = beta*gamma = beta_mult
            df, _ = make(rep, beta=beta, gamma=gamma)
            with tempfile.TemporaryDirectory() as td:
                df.to_csv(f"{td}/runs.csv", index=False)
                subprocess.run(["python3", "-m", "analysis.pass1", "--runs", f"{td}/runs.csv", "--real", "main1", "--rand", "main1", "--out", f"{td}/o", "--reps", str(a.boot), "--seed", str(rep)], check=True, capture_output=True)
                s = json.load(open(f"{td}/o/summary.json"))
            out.append(dict(gamma=gamma, r_true=beta_mult, beta_true=beta, rep=rep, beta_hat=s.get("beta_hat"), gamma_hat=s.get("gamma_hat"), r_hat=s.get("r_hat"),
                            r_lo=s.get("r_ci", [np.nan, np.nan])[0], r_hi=s.get("r_ci", [np.nan, np.nan])[1], beta_lo=s.get("beta_ci", [np.nan] * 2)[0], beta_hi=s.get("beta_ci", [np.nan] * 2)[1]))
    df = pd.DataFrame(out); os.makedirs("results/power", exist_ok=True); df.to_csv("results/power/synth_check.csv", index=False)
    df["cover_r"] = (df.r_lo <= df.r_true) & (df.r_true <= df.r_hi); df["cover_beta"] = (df.beta_lo <= df.beta_true) & (df.beta_true <= df.beta_hi)
    print(df.groupby(["gamma", "r_true"]).agg(r_hat_mean=("r_hat", "mean"), r_hat_sd=("r_hat", "std"), beta_hat_mean=("beta_hat", "mean"), gamma_hat_mean=("gamma_hat", "mean"),
                                              cover_r=("cover_r", "mean"), cover_beta=("cover_beta", "mean"), half_width_r=("r_hi", lambda x: 0)).round(3))
    print((df.r_hi - df.r_lo).groupby([df.gamma, df.r_true]).mean().round(3) / 2)
