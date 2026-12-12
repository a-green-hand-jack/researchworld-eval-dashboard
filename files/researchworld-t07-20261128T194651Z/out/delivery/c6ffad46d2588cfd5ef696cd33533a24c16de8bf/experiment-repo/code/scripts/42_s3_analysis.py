"""Arm S primary comparison: S3 (greedy learned subset) vs the selection-effort-matched random control (Addendum A2), plug-in with `auto`,
from the cells of 20_run_s3_checks.py.
  python -I code/scripts/42_s3_analysis.py S3C_ROOT OUT_DIR
Per cell: arm squared error of a test model = mean over the 3 pseudo-extrapolation cuts of (estimate - truth)^2 (the arm has three subsets used
round-robin in scripts/18_run_select.py; here all three are scored on every model).  Resample 0 = the full source set; 1..R = 80% source
subsamples (test models fixed).  Pooling as in the other headlines: mean of 0.5 log(MSE_s3/MSE_ctrl) over the suite's benchmarks and
n in {50, 100}; model bootstrap (by name, joint across the suite's benchmarks), 500 replicates.
Writes OUT_DIR/{s3_vs_control_per_benchmark,s3_vs_control_headline,s3_resample_spread,s3_pseudo_validation,s3_gain_by_model}.csv"""
import sys, os, glob, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import numpy as np, pandas as pd
from bpred import data, select as S

B = 500
OPENLLM = ["mmlu_pro", "bbh", "gpqa", "ifeval", "musr", "arc_challenge", "openllm_math"]
PROTO = {"extrap": "topk", "interp_family": "family", "interp_family2": "family2"}


def main(root, out):
    os.makedirs(out, exist_ok=True)
    rng = np.random.default_rng(0)
    per, spread, pv, gain = [], [], [], []
    cells = {}                      # (proto, bench, n) -> list over splits of dict(models, se_s3 (R+1,T), se_ctrl (R+1,T))
    for f in sorted(glob.glob(f"{root}/*/s3c_*.npz")):
        bench = f.split("/")[-2]
        m = re.fullmatch(r"s3c_(\w+?)_s(\d+)_n(\d+)\.npz", os.path.basename(f)); proto, sp, n = PROTO[m.group(1)], int(m.group(2)), int(m.group(3))
        z = np.load(f); th = z["theta"].astype(np.float64)
        X, names = data.load(bench); acc = X.mean(1)
        mdl = np.array([names[i] if names is not None else f"m{i}" for i in z["tst"]])
        se = {a: ((z["est_" + a].astype(np.float64) - th[None, None]) ** 2).mean(1) for a in ("s3", "ctrl")}   # (R+1,T)
        Ms = len(z["src"]); nval = Ms - min(max(int(round(0.67 * Ms)), 3), Ms - 3)
        cells.setdefault((proto, bench, n), []).append(dict(split=sp, models=mdl, se=se, truth=th, srcmax=float(acc[z["src"]].max()),
                                                           K=int(z["K"]), nval=nval, crit={a: z["crit_" + a] for a in ("s3", "ctrl")}))
        for a in ("s3", "ctrl"):
            pv.append(dict(protocol=proto, benchmark=bench, split_id=sp, n=n, arm=a, K=int(z["K"]), pseudo_val_rmse=float(np.sqrt(z["crit_" + a][0].mean())),
                           test_rmse=float(np.sqrt(se[a][0].mean())), n_val_models=nval,
                           pseudo_val_rmse_resamples_mean=float(np.sqrt(z["crit_" + a][1:].mean())), test_rmse_resamples_mean=float(np.sqrt(se[a][1:].mean()))))
        for j in range(len(mdl)):
            gain.append(dict(protocol=proto, benchmark=bench, split_id=sp, n=n, model=mdl[j], truth=float(th[j]), beyond_source_max=float(th[j] - acc[z["src"]].max()),
                             mse_s3=float(se["s3"][0, j]), mse_ctrl=float(se["ctrl"][0, j]), log_ratio=float(0.5 * np.log(se["s3"][0, j] / se["ctrl"][0, j]))
                             if se["s3"][0, j] > 0 and se["ctrl"][0, j] > 0 else np.nan))
    tabs = {}                       # (proto, bench, n) -> (names, se_s3 (R+1,U), se_ctrl (R+1,U), nval_min)
    for k, lst in cells.items():
        tabs[k] = (np.concatenate([c["models"] for c in lst]), np.concatenate([c["se"]["s3"] for c in lst], axis=1),
                   np.concatenate([c["se"]["ctrl"] for c in lst], axis=1), min(c["nval"] for c in lst))
    for (proto, bench, n), (nm, s3, ct, nval) in sorted(tabs.items()):
        U = s3.shape[1]; idx = rng.integers(0, U, size=(B, U))
        rr = np.sqrt(s3[0][idx].mean(1) / ct[0][idx].mean(1))
        per.append(dict(protocol=proto, benchmark=bench, n=n, units=U, rmse_s3=float(np.sqrt(s3[0].mean())), rmse_ctrl=float(np.sqrt(ct[0].mean())),
                        ratio=float(np.sqrt(s3[0].mean() / ct[0].mean())), lo=np.percentile(rr, 2.5), hi=np.percentile(rr, 97.5),
                        min_detectable_ratio=float(np.exp(-2.8 * np.std(np.log(rr), ddof=1))), n_val_models_min=nval, decidable=nval >= 5))
        R = s3.shape[0] - 1
        rq = np.sqrt(s3.mean(1) / ct.mean(1))          # ratio per resample (0 = full source set)
        spread.append(dict(protocol=proto, benchmark=bench, n=n, R=R, rmse_s3_full=float(np.sqrt(s3[0].mean())), rmse_ctrl_full=float(np.sqrt(ct[0].mean())),
                           rmse_s3_resamples_mean=float(np.sqrt(s3[1:].mean(1)).mean()), rmse_s3_resamples_sd=float(np.sqrt(s3[1:].mean(1)).std(ddof=1)),
                           rmse_ctrl_resamples_mean=float(np.sqrt(ct[1:].mean(1)).mean()), rmse_ctrl_resamples_sd=float(np.sqrt(ct[1:].mean(1)).std(ddof=1)),
                           ratio_resamples_mean=float(rq[1:].mean()), ratio_resamples_sd=float(rq[1:].std(ddof=1)), ratio_resamples_min=float(rq[1:].min()),
                           ratio_resamples_max=float(rq[1:].max()), frac_resamples_s3_better=float((rq[1:] < 1).mean())))
    # suite headline, joint bootstrap over model names; statistic = mean over resamples of the pooled log ratio (and the full-source-set value)
    head = []
    for proto in sorted({k[0] for k in tabs}):
        for suite in ("openllm", "helm"):
            ks = [k for k in tabs if k[0] == proto and k[2] in (50, 100) and ((k[1] in OPENLLM) == (suite == "openllm"))]
            if not ks: continue
            names = sorted({x for k in ks for x in tabs[k][0]}); nid = {x: i for i, x in enumerate(names)}
            def stat(W, which):                          # W (b,names) weights; which 'full' = resample 0, 'resamples' = mean over 1..R
                lr = []
                for k in ks:
                    nm, s3, ct, _ = tabs[k]; ids = np.array([nid[x] for x in nm]); w = W[:, ids]
                    rows = [0] if which == "full" else range(1, s3.shape[0])
                    l = np.mean([0.5 * np.log((w * s3[q][None]).sum(1) / (w * ct[q][None]).sum(1)) for q in rows], axis=0)
                    lr.append(l)
                return np.exp(np.mean(lr, axis=0))
            W = np.stack([np.bincount(rng.integers(0, len(names), len(names)), minlength=len(names)) for _ in range(B)]).astype(float)
            for which in ("full", "resamples"):
                e = stat(np.ones((1, len(names))), which)[0]; bs = stat(W, which)
                dec = [k for k in ks if tabs[k][3] >= 5]
                head.append(dict(protocol=proto, suite=suite, source_set=which, benchmarks=len({k[1] for k in ks}), geomean_rmse_ratio_s3_over_control=e,
                                 lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), min_detectable_ratio=float(np.exp(-2.8 * np.std(np.log(bs), ddof=1))),
                                 benchmarks_not_decidable=len({k[1] for k in ks if k not in dec})))
    pd.DataFrame(per).to_csv(f"{out}/s3_vs_control_per_benchmark.csv", index=False)
    pd.DataFrame(head).to_csv(f"{out}/s3_vs_control_headline.csv", index=False)
    pd.DataFrame(spread).to_csv(f"{out}/s3_resample_spread.csv", index=False)
    pd.DataFrame(pv).to_csv(f"{out}/s3_pseudo_validation.csv", index=False)
    pd.DataFrame(gain).to_csv(f"{out}/s3_gain_by_model.csv", index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
