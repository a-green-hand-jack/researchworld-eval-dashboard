"""Pass-1 analysis of a (real-label, random-label) sweep pair: M(d), gamma, edge fit (P1/P2), Kaplan-Meier delays (P3).
Implements prereg/PREREG.md section 2-3 (v1) and v2a. Inputs: tables/runs.csv (analysis.export).
usage: python -m analysis.pass1 --runs tables/runs.csv --real main1 --rand main1 --p 53 --param standard --out tables/pass1_p53_standard --reps 2000
Writes OUT/M.csv (per-d M with CI, per-(d,n) fits), OUT/edge.csv, OUT/delay.csv, OUT/summary.json.
Bootstrap is clustered: seeds are resampled within every (d, n) cell of the real-label runs and of the random-label runs."""
import argparse, json, os
import numpy as np, pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from analysis.power import fit_logit

THETA = 10


def fit_M(lnn, z, w_min=0.02):
    """P(fit | ln n) = sigmoid((lnM - ln n)/w): MLE of (lnM, w) for one width; tiny ridge on ln w keeps separable data finite."""
    def nll(th):
        t = (th[0] - lnn) / (np.exp(th[1]) + w_min)
        return np.sum(np.logaddexp(0, t) - z * t) + 1e-3 * th[1] ** 2
    best = None
    x0 = np.log(np.median(np.exp(lnn)))
    for x in ([x0, np.log(.2)], [np.log(np.exp(lnn).max()), np.log(.2)], [np.log(np.exp(lnn).min()), np.log(.2)]):
        r = minimize(nll, x, method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-7, maxiter=1500))
        if best is None or r.fun < best.fun: best = r
    return best.x[0], np.exp(best.x[1]) + w_min


def gamma_ls(lnds, lnMs, wts=None):
    """slope/intercept of ln M on ln d (OLS over widths with an identified M, i.e. P=0.5 inside or at the edge of the n grid)."""
    A = np.stack([np.ones_like(lnds), lnds], 1)
    W = np.ones_like(lnds) if wts is None else wts
    sol = np.linalg.lstsq(A * np.sqrt(W)[:, None], lnMs * np.sqrt(W), rcond=None)[0]
    return sol[1], sol[0]          # gamma, c


class Data:
    def __init__(self, real, rand):
        self.rand = {d: g for d, g in rand.groupby("d_model")}
        self.rcell = {k: g for k, g in real.groupby(["d_model", "n_train"])}
        self.mcell = {k: g for k, g in rand.groupby(["d_model", "n_train"])}


def boot_sample(cells, rng):
    return {k: g.iloc[rng.integers(0, len(g), len(g))] if rng is not None else g for k, g in cells.items()}


def M_estimates(mcell, rng=None):
    """per-width lnM (bracketed only: the fit must have both outcomes somewhere in the n grid) and gamma, c."""
    cells = boot_sample(mcell, rng)
    byd = {}
    for (d, n), g in cells.items(): byd.setdefault(d, []).append((np.log(n), g["fits"].astype(float).to_numpy()))
    out = {}
    for d, lst in byd.items():
        lnn = np.concatenate([np.full(len(z), l) for l, z in lst]); z = np.concatenate([z for _, z in lst])
        if z.min() == z.max():  # all fit or none fit: M is outside the n grid -> not identified
            out[d] = (np.nan, np.nan, z.max() == 1)
        else:
            lm, w = fit_M(lnn, z)
            if w < 0.03:   # separable data: the grid only brackets M; point = log-midpoint of the bracket, bootstrap draws uniformly inside it
                ul = np.unique(lnn); rate = np.array([z[lnn == u].mean() for u in ul])
                k = np.nonzero(rate >= 0.5)[0]
                if len(k) and k.max() + 1 < len(ul) and rate[k.max() + 1] < 0.5:
                    lo_, hi_ = ul[k.max()], ul[k.max() + 1]
                    lm = (lo_ + hi_) / 2 if rng is None else rng.uniform(lo_, hi_)
            out[d] = (lm, w, None)
    ds = np.array([d for d in out if np.isfinite(out[d][0])], float)
    if len(ds) >= 2:
        gam, c = gamma_ls(np.log(ds), np.array([out[int(d)][0] for d in ds]))
    else:
        gam = c = np.nan
    return out, gam, c


CRIT = {"95": ("D95_theta10", "val95_censored", 0.95), "99": ("D99_theta10", "val99_censored", 0.99), "loss": ("Dloss_theta10", None, "val_loss<0.1ln p"),
        "95t3": ("D95_theta3", "val95_censored", 0.95), "95t30": ("D95_theta30", "val95_censored", 0.95)}
DCOL = "D95_theta10"; CCOL = "val95_censored"; THR = 0.95


def edge_fit(rcell, diag_n, rng=None):
    cells = boot_sample(rcell, rng)
    lnd, lnn, z = [], [], []
    for (d, n), g in cells.items():
        if n not in diag_n: continue
        zz = g[DCOL].dropna().astype(float).to_numpy()
        lnd += [np.log(d)] * len(zz); lnn += [np.log(n)] * len(zz); z += list(zz)
    lnd, lnn, z = map(np.array, (lnd, lnn, z))
    if len(z) < 10 or z.min() == z.max(): return None
    return fit_logit(lnd, lnn, z)      # a, beta, w


def diagnostic_n(real, thr=0.5):
    """f is diagnostic if at some width P(val95 reached within budget) >= thr."""
    dg = real.assign(ok=~real[CCOL].astype(bool)).groupby(["n_train", "d_model"])["ok"].mean().groupby("n_train").max()
    return set(dg[dg >= thr].index)


def km_median(t, event, q=0.5):
    """Kaplan-Meier quantile of time-to-event; t = observed time, event = 1 if observed. Returns (median or nan if not reached, frac censored)."""
    t = np.asarray(t, float); e = np.asarray(event, bool)
    if len(t) == 0: return np.nan
    order = np.argsort(t, kind="stable"); t, e = t[order], e[order]
    S = 1.0; n = len(t)
    for i in range(n):
        if e[i]:
            S *= 1 - 1 / (n - i)
            if S <= 1 - q + 1e-12: return t[i]
    return np.nan


def delay_table(real, reps, rng):
    """Delay in three forms per cell (prereg v2b): t_train99, t_val95 (steps and in tau = 1/(lr*wd) units) and the ratio t_val95/t_train99.
    t_train99 and t_val95 use every fitted run; the ratio is given twice: excluding runs whose t_train99 is at the evaluation resolution
    (delay_ratio95, n_at_resolution_limit of them) and with them included (delay_ratio95_all, where t_train99 is the grid's first point, so the ratio is inflated)."""
    rows = []
    for (d, n), g0 in real.groupby(["d_model", "n_train"]):
        g_all = g0[g0["t_train99"].notna()]
        if len(g_all) == 0: continue
        tau = float(1 / (g_all["lr"].iloc[0] * g_all["wd"].iloc[0])) if "lr" in g_all and (g_all["wd"].iloc[0] > 0) else np.nan
        g_ok = g_all[~g_all["at_resolution_limit"].astype(bool)]
        r = dict(d_model=d, n_train=n, train_frac=g_all["train_frac"].iloc[0], n_runs=len(g_all), n_ratio_runs=len(g_ok),
                 n_at_resolution_limit=int(g0["at_resolution_limit"].sum()), tau_steps=tau)
        for name, tcol, g in (("t_train99", "t_train99", g_all), ("t_val95", "t_val95", g_all), ("delay_ratio95", None, g_ok), ("delay_ratio95_all", None, g_all)):
            if len(g) == 0: continue
            ev = np.ones(len(g), bool) if name == "t_train99" else (~g["val95_censored"].astype(bool)).to_numpy()
            if tcol: tt = g[tcol].fillna(g["ended_step"]).to_numpy()
            else: tt = (g["t_val95"].fillna(g["ended_step"]) / g["t_train99"]).to_numpy()   # censored ratio = lower bound
            med = km_median(tt, ev)
            bs = np.array([km_median(tt[ix], ev[ix]) for ix in (rng.integers(0, len(tt), len(tt)) for _ in range(reps))], float)
            lo, hi = (np.nanpercentile(bs, [2.5, 97.5]) if np.isfinite(bs).mean() > .5 else (np.nan, np.nan))
            r.update({f"{name}_km_median": med, f"{name}_ci_lo": lo, f"{name}_ci_hi": hi, f"{name}_ci_finite_frac": float(np.isfinite(bs).mean())})
            if tcol: r.update({f"{name}_tau_median": med / tau, f"{name}_tau_ci_lo": lo / tau, f"{name}_tau_ci_hi": hi / tau})
        r["censored_fraction"] = float(g_all["val95_censored"].astype(bool).mean())
        r["D_rate"] = float(g_all[DCOL].dropna().astype(float).mean()) if g_all[DCOL].notna().any() else np.nan
        rows.append(r)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--real", required=True); ap.add_argument("--rand", required=True)
    ap.add_argument("--p", type=int, default=53); ap.add_argument("--param", default="standard")
    ap.add_argument("--rand-param", default=None, help="parametrization of the random-label (M) runs; default = --param")
    ap.add_argument("--out", required=True); ap.add_argument("--reps", type=int, default=2000)
    ap.add_argument("--commit", default=""); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra-real", default="", help="comma list of extra real-run sets PHASE:PARAM:DLIST (DLIST '+'-separated widths, e.g. main1:standard:32), restricted to the n of the main set; ws == standard at d=32")
    ap.add_argument("--extra-rand", default="", help="same for random-label runs (M of the ws arm uses main1 d=32, identical by construction)")
    ap.add_argument("--real-seeds", default="", help="comma list of real-label seeds to keep (e.g. 3000,3001,3002,3003,3004,3005 = pass 1 only); default all")
    ap.add_argument("--crit", default="95", choices=list(CRIT), help="generalization criterion defining the delayed event D: val acc 0.95 (primary), 0.99 or val loss (robustness)")
    a = ap.parse_args()
    global DCOL, CCOL, THR
    DCOL, CCOL, THR = CRIT[a.crit][0], CRIT[a.crit][1], CRIT[a.crit][2]
    global THETA
    THETA = {"95t3": 3, "95t30": 30}.get(a.crit, 10)
    if a.crit == "loss": CCOL = "val95_censored"   # diagnostic-n uses the same budget censoring as the primary
    R = pd.read_csv(a.runs)
    rp = a.rand_param or a.param
    real = R[(R.label == "real") & R.phase.isin(a.real.split(",")) & (R.p == a.p) & (R.parametrization == a.param)]
    rand = R[(R.label == "random") & R.phase.isin(a.rand.split(",")) & (R.p == a.p) & (R.parametrization == rp)]
    def extra(df0, spec, label, p, ns):
        add = []
        for sp in filter(None, spec.split(",")):
            ph, pa, dl = sp.split(":"); dl = [int(x) for x in dl.split("+")]
            add.append(R[(R.label == label) & (R.phase == ph) & (R.p == p) & (R.parametrization == pa) & R.d_model.isin(dl) & R.n_train.isin(ns)])
        return pd.concat([df0] + add) if add else df0
    if a.real_seeds: real = real[real.seed.isin([int(x) for x in a.real_seeds.split(",")])]
    real = extra(real, a.extra_real, "real", a.p, set(real.n_train)); rand = extra(rand, a.extra_rand, "random", a.p, set(rand.n_train))
    os.makedirs(a.out, exist_ok=True)
    rng = np.random.default_rng(a.seed)
    D = Data(real, rand)
    diag = diagnostic_n(real)
    # --- M
    Md, gam, c = M_estimates(D.mcell)
    bM = []
    for _ in range(a.reps):
        o, g, cc = M_estimates(D.mcell, rng); bM.append((o, g, cc))
    rows = []
    for d, (lm, w, allfit) in sorted(Md.items()):
        bs = np.array([b[0][d][0] for b in bM if d in b[0]], float)
        lo, hi = (np.exp(np.nanpercentile(bs, [2.5, 97.5])) if np.isfinite(bs).sum() > a.reps * .5 else (np.nan, np.nan))
        rows.append(dict(d_model=d, M_hat=np.exp(lm), M_ci_lo=lo, M_ci_hi=hi, transition_width_w=w,
                         identified=bool(np.isfinite(lm)), all_fit_in_grid=allfit if allfit is not None else False,
                         p=a.p, parametrization=rp, lr=float(rand.lr.iloc[0]), wd=float(rand.wd.iloc[0]), budget=int(rand.step_budget.iloc[0])))
    Mdf = pd.DataFrame(rows)
    gb = np.array([b[1] for b in bM], float)
    gam_ci = np.nanpercentile(gb, [2.5, 97.5]) if np.isfinite(gb).sum() > a.reps * .5 else (np.nan, np.nan)
    Mdf["gamma_hat"] = gam; Mdf["gamma_ci_lo"], Mdf["gamma_ci_hi"] = gam_ci
    Mdf.to_csv(f"{a.out}/M.csv", index=False)
    rand[["run_id", "d_model", "n_train", "seed", "fits", "p", "lr", "wd", "step_budget"]].to_csv(f"{a.out}/M_runs.csv", index=False)
    # --- edge
    fit = edge_fit(D.rcell, diag)
    summ = dict(p=a.p, parametrization=a.param, n_real_runs=int(len(real)), n_rand_runs=int(len(rand)), diag_n=sorted(int(x) for x in diag),
                gamma_hat=gam, gamma_ci=list(map(float, gam_ci)), prereg_commit=a.commit)
    if fit is None or not np.isfinite(gam):
        summ["edge"] = "not estimable (no diagnostic cells with both outcomes, or gamma not identified)"
    else:
        a_h, b_h, w_h = fit
        bs = []
        for k in range(a.reps):
            f_ = edge_fit(D.rcell, diag, rng); o, g, cc = bM[k]
            if f_ is None or not np.isfinite(g): continue
            bs.append((f_[1], g, f_[1] * g, f_[0], f_[2], cc))
        bs = np.array(bs, float)
        pc = lambda x: list(map(float, np.nanpercentile(x, [2.5, 97.5])))
        summ.update(a=a_h, beta_hat=b_h, w_hat=w_h, r_hat=b_h * gam, beta_ci=pc(bs[:, 0]), r_ci=pc(bs[:, 2]), n_boot_ok=int(len(bs)),
                    w_ci=pc(bs[:, 4]), a_ci=pc(bs[:, 3]),
                    beta_excludes={"0.5": bool(not (pc(bs[:, 0])[0] <= .5 <= pc(bs[:, 0])[1])), "1": bool(not (pc(bs[:, 0])[0] <= 1 <= pc(bs[:, 0])[1])),
                                   "1.2": bool(not (pc(bs[:, 0])[0] <= 1.2 <= pc(bs[:, 0])[1]))},
                    r_excludes_1=bool(not (pc(bs[:, 2])[0] <= 1 <= pc(bs[:, 2])[1])))
        # per-n edge and level
        er = []
        Mpos = {d: v[0] for d, v in Md.items() if np.isfinite(v[0])}
        dgrid = sorted(set(real.d_model))
        for n in sorted(real.n_train.unique()):
            de = float(np.exp(a_h + b_h * np.log(n)))
            dm = float(np.exp((np.log(n) - c) / gam)) if gam > 0 else np.nan
            er.append(dict(n_train=int(n), train_frac=float(n / a.p ** 2), d_edge=de, d_mem=dm, level_ratio=de / dm if dm == dm else np.nan,
                           diagnostic=bool(n in diag), in_grid_range=bool(min(dgrid) <= de <= max(dgrid)), n_cells=int(sum(1 for (d, nn) in D.rcell if nn == n)),
                           theta=THETA, threshold=THR))
        edf = pd.DataFrame(er)
        # CI for d_edge(n): from bootstrap (a, beta)
        ci = []
        for n in edf.n_train:
            v = np.exp(bs[:, 3] + bs[:, 0] * np.log(n)); ci.append(np.nanpercentile(v, [2.5, 97.5]))
        edf["ci_lo"], edf["ci_hi"] = np.array(ci).T
        for k, v in summ.items():
            if k in ("beta_hat", "r_hat", "gamma_hat", "w_hat"): edf[k] = v
        edf["beta_ci_lo"], edf["beta_ci_hi"] = summ["beta_ci"]; edf["r_ci_lo"], edf["r_ci_hi"] = summ["r_ci"]
        edf["gamma_ci_lo"], edf["gamma_ci_hi"] = gam_ci
        edf["prereg_commit"] = a.commit
        edf.to_csv(f"{a.out}/edge.csv", index=False)
    # --- delays
    delay_table(real, 500, rng).to_csv(f"{a.out}/delay.csv", index=False)
    # --- regime counts per cell
    rc = real.groupby(["d_model", "n_train"]).agg(n_runs=("seed", "size"), R1=("regime95", lambda s: (s == "R1").sum()), R2=("regime95", lambda s: (s == "R2").sum()),
                                                  R3=("regime95", lambda s: (s == "R3").sum()), R4=("regime95", lambda s: (s == "R4").sum()),
                                                  inc=("regime95", lambda s: (s == "inc").sum())).reset_index()
    rc.to_csv(f"{a.out}/regime_counts.csv", index=False)
    json.dump(summ, open(f"{a.out}/summary.json", "w"), indent=1, default=float)
    if "a" in summ:   # one-row file of the edge fit (figtab-repo#3): d_edge(n) = exp(a + beta ln n)
        pd.DataFrame([dict(p=a.p, parametrization=a.param, criterion=a.crit, theta=THETA, threshold=THR, a=summ["a"], a_ci_lo=summ["a_ci"][0], a_ci_hi=summ["a_ci"][1], beta=summ["beta_hat"],
                           beta_ci_lo=summ["beta_ci"][0], beta_ci_hi=summ["beta_ci"][1], w=summ["w_hat"], gamma=gam, gamma_ci_lo=gam_ci[0], gamma_ci_hi=gam_ci[1], r=summ["r_hat"],
                           r_ci_lo=summ["r_ci"][0], r_ci_hi=summ["r_ci"][1], n_boot_ok=summ["n_boot_ok"], prereg_commit=a.commit)]).to_csv(f"{a.out}/fit_params.csv", index=False)
    print(json.dumps(summ, indent=1, default=float))


if __name__ == "__main__":
    main()
