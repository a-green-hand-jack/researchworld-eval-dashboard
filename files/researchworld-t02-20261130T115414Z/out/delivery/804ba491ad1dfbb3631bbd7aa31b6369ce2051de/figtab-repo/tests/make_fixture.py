"""SYNTHETIC LAYOUT FIXTURE. Numbers are random and mean nothing; never delivered, never
used for a paper figure. Only checks that scripts render, fit the width and type size."""
import sys, numpy as np, pandas as pd
out = sys.argv[1]
rng = np.random.default_rng(0)
rows = []
for arch, ws in [("mlp", [32, 64, 128, 256, 512]), ("transformer", [32, 64, 128])]:
    for f in (0.3, 0.4, 0.5):
        for w in ws:
            for metric, scale in [("delta_tau", 10), ("delta_steps", 1e4)]:
                m = scale * (1 + 0.2 * np.log2(w / 32)) * rng.uniform(0.8, 1.2)
                rows.append(dict(arch=arch, width=w, f=f, eta_lam=1e-3, metric=metric, median=m,
                                 ci_lo=m * 0.8, ci_hi=m * 1.25, n=5, n_censored=int(w == ws[-1] and f == 0.3),
                                 lower_bound=bool(w == ws[-1] and f == 0.3), seed_set="confirmatory"))
pd.DataFrame(rows).to_csv(f"{out}/km_cells.csv", index=False)
pd.DataFrame([dict(id=i, committed_in="fixture", refuted_if="outside committed interval (fixture)", expl_value=np.nan if i == "P1" else 1.5,
                   expl_ci_lo=np.nan if i == "P1" else 1.1, expl_ci_hi=np.nan if i == "P1" else 2.0, conf_value=1.2, conf_ci_lo=.9, conf_ci_hi=1.6,
                   n_conf=5, verdict=v) for i, v in [("P1", "undecided"), ("P2", "holds"), ("P3", "refuted"), ("P4", "descriptive"), ("P5", "undecided")]]).to_csv(f"{out}/scorecard.csv", index=False)
pd.DataFrame([dict(predictor="params", heldout_arch_logloss=.5, heldout_arch_ci="[.4,.6]", heldout_p_logloss=.4,
                   heldout_p_ci="[.3,.5]", diff_vs_params=0, diff_ci="--", verdict="ref")]).to_csv(f"{out}/predictor_comparison.csv", index=False)

# ---- tables for Fig. 2-5 (same disclaimer: random numbers) ----
rows = []
for param, a in [("standard", 1.0), ("mup", 1.0), ("alpha", 0.5), ("alpha", 2.0)]:
    for w in [32, 64, 128, 256]:
        m = 10 * (1 + 0.2 * np.log2(w / 32)) * rng.uniform(0.8, 1.2)
        rows.append(dict(arch="mlp", width=w, f=0.3, eta_lam=1e-3, metric="delta_tau", median=m, ci_lo=m * .8, ci_hi=m * 1.3,
                         n=5, n_censored=0, lower_bound=False, seed_set="confirmatory", param=param, alpha_init=a))
import pandas as _pd
_k = _pd.read_csv(f"{out}/km_cells.csv"); _k["param"] = "standard"; _k["alpha_init"] = 1.0
_pd.concat([_k, _pd.DataFrame(rows)]).to_csv(f"{out}/km_cells.csv", index=False)
fl = []
for w in [32, 64, 128, 256]:
    for q, v in (("delta_tau", 10 + w / 20), ("floor", 6), ("net", 4 + w / 20)):
        fl.append(dict(width=w, quantity=q, median=v, ci_lo=v * .8, ci_hi=v * 1.25, lower_bound=False))
_pd.DataFrame(fl).to_csv(f"{out}/floor_cells.csv", index=False)
runs, cur = [], []
for w in [32, 64, 128, 256]:
    rid = f"r{w}"; tf, tg = 150, 4000 + 30 * w
    runs.append(dict(run_id=rid, arch="mlp", width=w, f=0.3, eta_lam=1e-3, seed=100, t_fit=tf, t_gen=tg))
    for s in range(0, 20000, 50):
        cur.append(dict(run_id=rid, step=s, norm=60 + 0.1 * w - 15 * (1 - np.exp(-s / tg))))
_pd.DataFrame(runs).to_csv(f"{out}/runs.csv", index=False); _pd.DataFrame(cur).to_csv(f"{out}/curves.csv", index=False)
ns = []
for w in [32, 64, 128, 256]:
    for q, k in (("norm_eq", .5), ("norm_gen", .1)):
        v = 5 * (w * 200) ** k / 5; ns.append(dict(arch="mlp", width=w, n_params=w * 200, quantity=q, median=v, ci_lo=v * .95, ci_hi=v * 1.05, cv=.03))
_pd.DataFrame(ns).to_csv(f"{out}/norm_scaling.csv", index=False)
_pd.DataFrame([dict(quantity="norm_eq", slope=.5, ci_lo=.45, ci_hi=.55, band_lo=.4, band_hi=.6),
               dict(quantity="norm_gen", slope=.1, ci_lo=.05, ci_hi=.15, band_lo=-1, band_hi=.25)]).to_csv(f"{out}/norm_slopes.csv", index=False)
iv = []
for w in [64, 128, 256]:
    for kind, xs in (("rescale", [.5, .75, 1.5, 2]), ("rescale_matched", [.5, .75, 1.5, 2]),
                     ("constrained_eta", [.6, .8, 1.0]), ("constrained_angular", [.6, .8, 1.0])):
        for x in xs:
            r = x ** 1.5; iv.append(dict(width=w, kind=kind, x=x, ratio=r, ci_lo=r * .8, ci_hi=r * 1.2, n=3, n_censored=0, lower_bound=(x == 2)))
_pd.DataFrame(iv).to_csv(f"{out}/interventions.csv", index=False)
rg = []
for e in (1e-3, 3e-3):
    for w in [32, 64, 128, 256]:
        for f in (.2, .3, .4, .5):
            rho = (w / 64) * (f / .3) ** 1.5; c = "C0" if rho < .6 else ("C1" if rho < 1 else ("C3" if f > .35 else "C2"))
            rg.append(dict(arch="mlp", width=w, f=f, eta_lam=e, regime_class=c, rho=rho, **{f"frac_{k}": float(k == c) for k in ("C0", "C1", "C2", "C3")}))
_pd.DataFrame(rg).to_csv(f"{out}/regime_grid.csv", index=False)
cp = []
for a_, ws in (("mlp", [32, 64, 128, 256]), ("transformer", [32, 64, 128])):
    for w in ws:
        n = w * (200 if a_ == "mlp" else 900); c = 0.3 * n; cp.append(dict(arch=a_, width=w, n_params=n, variant="C_eff", c_lo=c * .8, c_hi=c * 1.2))
_pd.DataFrame(cp).to_csv(f"{out}/capacity.csv", index=False)

# ---- Outline rev. 6/7 additions: predictions, lr_multiplier, params, exploratory rows (random numbers) ----
_k = _pd.read_csv(f"{out}/km_cells.csv")
_k["params"] = _k.width * 1000
_k["tag"] = "fixture"
_ex = _k[(_k.arch == "mlp") & (_k.param == "standard") & (_k.f == 0.3) & (_k.seed_set == "confirmatory")].copy()
_ex["seed_set"] = "exploratory"; _ex["median"] = _ex["median"] * 1.1; _ex["n"] = 3
_pd.concat([_k, _ex]).to_csv(f"{out}/km_cells.csv", index=False)
_pd.DataFrame([
    dict(id="P1", arch="mlp", quantity="delta_tau_law", width=np.nan, lo=np.nan, hi=np.nan, coef=60., exponent=-.9, ref_width=32, committed_in="fixture"),
    dict(id="P1", arch="mlp", quantity="delta_tau", width=48, lo=18, hi=33, committed_in="fixture"),
    dict(id="P1", arch="mlp", quantity="delta_tau", width=192, lo=6.5, hi=12, committed_in="fixture"),
    dict(id="P3", arch="mlp", quantity="lr_mult_star", width=64, lo=2, hi=6, committed_in="fixture"),
    dict(id="P4", arch="mlp", quantity="norm_gen", width=np.nan, lo=65, hi=80, committed_in="fixture")]).to_csv(f"{out}/predictions.csv", index=False)
_pd.DataFrame([dict(width=64, lr_mult=m, median=1e4 / m ** .8, ci_lo=.8e4 / m ** .8, ci_hi=1.3e4 / m ** .8, n=5,
                    n_censored=int(m == 1) * 0, lower_bound=False) for m in (1, 2, 4, 8)]).to_csv(f"{out}/lr_multiplier.csv", index=False)

# ---- Outline rev. 7: P5 R-hat curve, P3 collapse (random numbers) ----
_pr = _pd.read_csv(f"{out}/predictions.csv")
_rh = _pd.DataFrame([dict(id="P5", arch="mlp", quantity="delta_tau_rhat", width=w, value=10., lo=8., hi=12.5, committed_in="fixture") for w in (64, 128, 256)])
_pd.concat([_pr, _rh]).to_csv(f"{out}/predictions.csv", index=False)
_co = []
for w in (64, 96, 128, 192, 256, 320):
    x = (w / 64) ** .7; y = 9000 / x ** 1.0 * rng.uniform(.9, 1.1)
    _co.append(dict(kind="width", width=w, lr_mult=1, x_eff=x, median=y, ci_lo=y * .85, ci_hi=y * 1.2, lower_bound=False, resid=np.log(y / (9000 / x))))
for w in (64, 128):
    for m in (1, 2, 4, 6):
        x = m * (w / 64) ** .7; y = 9000 / x * rng.uniform(.9, 1.1)
        _co.append(dict(kind="lr", width=w, lr_mult=m, x_eff=x, median=y, ci_lo=y * .85, ci_hi=y * 1.2, lower_bound=False, resid=np.log(y / (9000 / x))))
_pd.DataFrame(_co).to_csv(f"{out}/collapse.csv", index=False)
_pd.DataFrame([dict(gamma=.7, gamma_lo=.55, gamma_hi=.85, A=9000., b=1.0, b_lo=.8, b_hi=1.2, resid_rms=.07)]).to_csv(f"{out}/collapse_fit.csv", index=False)
