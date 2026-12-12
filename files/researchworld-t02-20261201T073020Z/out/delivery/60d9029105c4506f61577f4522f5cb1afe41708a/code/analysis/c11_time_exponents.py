"""C11 time exponents with the evaluation grid in the intervals (internal-review M5, experiment-repo#12).  Exploratory/sensitivity: the frozen C11 statistics are in claims_v2c.
usage: python -m analysis.c11_time_exponents --runs tables/runs.csv --out DIR [--fine tables_c11fine/runs.csv] [--reps 1000]
The stored t_train99 / t_val95 are the first evaluated step at which the criterion holds, so the true crossing time lies in (previous evaluated step, step] (the grid is every 20 steps to
step 400, then ratio 1.04).  For a slope with a fixed effect per n, slope = sum_i xs_i ln t_i / sum xs_i^2 is linear in ln t_i, so its extreme values over the boxes are exact: the upper bound takes
the upper end of the box where xs_i > 0 and the lower end where xs_i < 0 (and the reverse for the lower bound).  Reported for the point values, for the bounds, and for the bootstrap (paired seeds, as
claims_v2c): the interval of the bounds is [2.5% of the lower bounds, 97.5% of the upper bounds].
--fine: a rerun of the same d=64 cells with evaluation every 2 steps to step 300 (grok.manifests c11fine); its t_train99 replaces the 20-step value (consistency with the stored run is counted),
so the t_train99 slopes then have a 2-step quantization (bounds with a box of 2 steps are reported too).  t_val95 keeps the stored values with its own (4 %) box."""
import argparse, json, os
import numpy as np, pandas as pd
from analysis.boundaries import n_hi_runs
from analysis.claims_v2b import resample_paired, ci
from analysis.claims_v2c import knob_arm
from analysis.requests_rev21 import a_from_base
from grok.core import eval_steps

GRID = np.array(eval_steps(30000))
def prev_step(t):
    t = np.asarray(t, float); i = np.searchsorted(GRID, t); return GRID[np.maximum(i - 1, 0)].astype(float)

def fe_coef(k, n, x):
    """coefficients xs_i/den of ln t_i in the slope of ln t on ln knob with a fixed effect per n (the knob is x = ln k)."""
    xv = np.log(k); g = pd.Series(xv).groupby(n); xs = xv - g.transform("mean").to_numpy(); den = (xs ** 2).sum()
    return xs / den if den > 0 else np.full(len(xs), np.nan)

def slope_triplet(df, col, lo_col=None, hi_col=None):
    """point slope, lower and upper bound over the boxes (lo, hi] of each run's time."""
    z = df[df[col].notna()]
    if len(z) < 3: return dict(est=np.nan, lo=np.nan, hi=np.nan)
    w = fe_coef(z.k.to_numpy(float), z.n_train.to_numpy(), None)
    hi_t = z[col].to_numpy(float); lo_t = prev_step(hi_t) if lo_col is None else z[lo_col].to_numpy(float)
    if hi_col is not None: hi_t = z[hi_col].to_numpy(float)
    lo_t = np.maximum(lo_t, 1.0)
    est = float((w * np.log(z[col].to_numpy(float))).sum())
    up = float((w * np.where(w > 0, np.log(hi_t), np.log(lo_t))).sum()); dn = float((w * np.where(w > 0, np.log(lo_t), np.log(hi_t))).sum())
    return dict(est=est, lo=dn, hi=up)

def stats(dfs, lv, base, d, fine):
    al = pd.concat([z.assign(k=l) for z, l in zip(dfs, lv)])
    tt = slope_triplet(al, "t_train99"); tv = slope_triplet(al, "t_val95")
    out = dict(m_fit_est=tt["est"], m_fit_lo=tt["lo"], m_fit_hi=tt["hi"], m_val_est=tv["est"], m_val_lo=tv["lo"], m_val_hi=tv["hi"])
    if fine:
        # fine values: box of 2 steps (the finer grid), plus the point value
        a2 = al.assign(t_fine_lo=np.maximum(al.t_train99_fine - 2.0, 1.0))
        tf = slope_triplet(a2.assign(t_train99=a2.t_train99_fine), "t_train99", lo_col="t_fine_lo")
        out.update(m_fit_fine_est=tf["est"], m_fit_fine_lo=tf["lo"], m_fit_fine_hi=tf["hi"])
    a = a_from_base(dfs[lv.index(base)], d); out["a"] = a
    return out

def combine(o, a_fro):
    r = {}
    for tag, ft in (("grid20", ""), ("fine", "_fine")):
        if f"m_fit{ft}_est" not in o: continue
        for ak, av in (("a_frozen", a_fro), ("a_base", o["a"])):
            r[f"pred_{tag}_{ak}_est"] = (o["m_val_est"] - o[f"m_fit{ft}_est"]) / av
            r[f"pred_{tag}_{ak}_lo"] = (o["m_val_lo"] - o[f"m_fit{ft}_hi"]) / av
            r[f"pred_{tag}_{ak}_hi"] = (o["m_val_hi"] - o[f"m_fit{ft}_lo"]) / av
    return r

def run_knob(R, knob, levels, base, d, reps, rng, fine, a_fro=3.77):
    fr = knob_arm(R, knob, levels, base, d); lv = list(levels)
    def stt(dfs):
        o = stats(dfs, lv, base, d, fine); o.update(combine(o, a_fro)); return o
    est = stt([fr[l] for l in lv]); B = {k: [] for k in est}
    for _ in range(reps):
        r = stt(resample_paired([fr[l] for l in lv], rng))
        for k in est: B[k].append(r[k])
    out = {k: dict(est=est[k], ci=list(ci(B[k]))) for k in est}
    # interval of the bounds: [2.5% of the lower bounds, 97.5% of the upper bounds]
    summ = {}
    names = {"m_fit": "mech slope of ln t_train99 (20-step grid, boxes (t-20,t])", "m_val": "mech slope of ln t_val95 (boxes = previous evaluated step to step)"}
    if fine: names["m_fit_fine"] = "mech slope of ln t_train99 (2-step grid, boxes (t-2,t])"
    for k in names: summ[k] = dict(what=names[k], est=est[f"{k}_est"], bounds=[est[f"{k}_lo"], est[f"{k}_hi"]], ci_of_bounds=[out[f"{k}_lo"]["ci"][0], out[f"{k}_hi"]["ci"][1]], ci_of_point=out[f"{k}_est"]["ci"])
    for tag in ("grid20", "fine"):
        for ak in ("a_frozen", "a_base"):
            if f"pred_{tag}_{ak}_est" in est:
                kk = f"pred_{tag}_{ak}"
                summ[kk] = dict(what=f"(m_val - m_fit)/a, m_fit from the {tag} t_train99, {ak}", est=est[f"{kk}_est"], bounds=[est[f"{kk}_lo"], est[f"{kk}_hi"]], ci_of_bounds=[out[f"{kk}_lo"]["ci"][0], out[f"{kk}_hi"]["ci"][1]], ci_of_point=out[f"{kk}_est"]["ci"])
    summ["a"] = out["a"]
    return summ

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--out", required=True)
    ap.add_argument("--fine", default=None); ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0); a = ap.parse_args()
    R = pd.read_csv(a.runs); res = {}
    if a.fine:
        F = pd.read_csv(a.fine); F = F[F.label == "real"][["lr", "wd", "n_train", "seed", "t_train99"]].rename(columns={"t_train99": "t_train99_fine"})
        keys = ["lr", "wd", "n_train", "seed"]
        for c in ("lr", "wd"): R[c + "_k"] = R[c].round(6); F[c + "_k"] = F[c].round(6)
        mk = ["lr_k", "wd_k", "n_train", "seed"]
        R = R.merge(F.drop(columns=["lr", "wd"]), on=mk, how="left")
        sub = R[(R.d_model == 64) & (R.label == "real") & (R.p == 53) & (R.parametrization == "standard") & R.t_train99_fine.notna()]
        ok = (sub.t_train99_fine <= sub.t_train99) & (sub.t_train99_fine > sub.t_train99 - 20)
        res["consistency"] = dict(n_fine_runs_matched=int(len(sub)), n_fine_in_box_of_stored=int(ok.sum()), n_fine_not_in_box=int((~ok).sum()), n_fine_equal_to_stored_batch=int((sub.t_train99_fine == sub.t_train99).sum()),
                                  n_fine_unmatched=int(F.shape[0] - len(sub)))
    else: R["t_train99_fine"] = np.nan
    fine = a.fine is not None; rng = np.random.default_rng(a.seed)
    res["wd"] = run_knob(R, "wd", (0.5, 1.0, 2.0), 1.0, 64, a.reps, rng, fine)
    res["lr"] = run_knob(R, "lr", (1.5e-3, 3e-3, 6e-3), 3e-3, 64, a.reps, rng, fine)
    res["note"] = "exploratory sensitivity of claims_v2c c11 (frozen) and requests_rev21 c11_decomp (post hoc); n_hi slopes are not touched"
    os.makedirs(a.out, exist_ok=True); json.dump(res, open(f"{a.out}/c11_time_exponents{'_fine' if fine else ''}.json", "w"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))

if __name__ == "__main__":
    main()
