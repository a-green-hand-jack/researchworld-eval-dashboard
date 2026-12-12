"""E5 offline analysis: are the certificates a single run can emit calibrated?

Input: results/e5/<dataset>__<model>__s<seed>.npz from run_e5.py (trajectories of the unbiased KernelSHAP estimator,
R independent reruns per instance, T checkpoints of 128 coalitions each, with in-run SE for the full stream 'all' and the
two disjoint half-streams 'A', 'B'). Reference phi* comes from exact enumeration / TreeSHAP / additive-logit LR.

Rules (all evaluated on exactly the same runs; a run stops at the FIRST checkpoint where the rule certifies):
  plugin    boundary pair only: (|phi|_(k)-|phi|_(k+1)) / sqrt(se_k^2+se_k+1^2) >= z_{1-delta}   (naive plug-in z, no correction)
  shapk     SHAP@k overlap rule (Kariyappa et al. 2024, Thm 2): beta_l - alpha_h <= eps with per-feature CIs of level delta/d
            (here: CI half-width z_{1-delta/(2d)} * se, se in-run; eps = eps_rel * boundary scale). eps_rel in {0, 0.1}
  pairwise  every (High, Low) pair separated: gap_ij >= z_{1-delta/(k(d-k))} sqrt(se_i^2+se_j^2)   (Bonferroni over pairs)
  splithalf top-k set of stream A == top-k set of stream B  (needs no variance model)
  fixed     no certificate: deliver at a fixed checkpoint
Calibrated quantity: P(delivered top-k == top-k of phi* | certified) (exact, and eps-tolerant at the cut, eps=0.1),
computed over fresh reruns (every rerun is an independent run of the whole procedure). Compared with the
nominal 1-delta, per instance (heterogeneity) and pooled, and with a fixed budget of the same mean cost.
Usage: python src/e5_analysis.py [--k 1 3 5] [--delta 0.05 0.2]   -> results/tables/e5_instance.csv, results/tables/e5_summary.csv
"""
import os, sys, glob, argparse
sys.path.insert(0, os.path.dirname(__file__))
import numpy as np, pandas as pd
from scipy.stats import norm
import metrics as M
from scipy.stats import beta as _beta

def cp_lower_1s(x, n, a=0.05):
    """exact one-sided (1-a) lower confidence bound for a binomial proportion x/n (Clopper-Pearson)."""
    return 0.0 if (n == 0 or x == 0) else float(_beta.ppf(a, x, n - x + 1))

ROOT = os.path.join(os.path.dirname(__file__), "..")
TMIN = 1  # first checkpoint index allowed to certify (needs >= 2 batches for an SE)

def _sorted(V, S):
    a = np.abs(V); idx = np.argsort(-a, axis=-1, kind="stable")
    return np.take_along_axis(a, idx, -1), np.take_along_axis(S, idx, -1), idx

def cert_rules(V, S, k, delta, eps_rels=(0.0, 0.1)):
    """V,S: (n,R,T,3,d). Returns {rule_name: bool (n,R,T)}."""
    d = V.shape[-1]; out = {}
    a, s, _ = _sorted(V[..., 0, :], S[..., 0, :])
    with np.errstate(invalid="ignore", divide="ignore"):
        ok = np.isfinite(s).all(-1); ok[..., :TMIN] = False
        z1 = norm.ppf(1 - delta)
        zb = np.sqrt(s[..., k - 1] ** 2 + s[..., k] ** 2)
        out["plugin"] = ok & ((a[..., k - 1] - a[..., k]) >= z1 * zb)
        zc = norm.ppf(1 - delta / (2 * d))
        lo_h = (a[..., :k] - zc * s[..., :k]).min(-1); hi_l = (a[..., k:] + zc * s[..., k:]).max(-1)
        scale = 0.5 * (a[..., k - 1] + a[..., k])
        for e in eps_rels:
            out[f"shapk_e{e:g}"] = ok & ((hi_l - lo_h) <= e * scale)
        zp = norm.ppf(1 - delta / (k * (d - k)))
        gap = a[..., :k, None] - a[..., None, k:]; sd = np.sqrt(s[..., :k, None] ** 2 + s[..., None, k:] ** 2)
        out["pairwise"] = ok & (gap >= zp * sd).all((-1, -2))
    mA = M.topk_mask(V[..., 1, :], k); mB = M.topk_mask(V[..., 2, :], k)
    sh = (mA == mB).all(-1); sh[..., :TMIN] = False
    out["splithalf"] = sh
    return out

def first_true(c):
    """c (n,R,T) -> index of first True along T, or T-1 when never (with flag)."""
    any_ = c.any(-1); t = np.where(any_, c.argmax(-1), c.shape[-1] - 1)
    return t, any_

_KERN = {}
def kernel_matched(dataset, model, mseed, inst, k, cost_rows):
    """top-k correctness of ONE plain shap Kernel run (l1_reg=False, the estimator arm of results/raw) at the same row cost as the
    certified run: log-linear interpolation of the instance's r_k over the kernel budget grid (clamped at the grid ends); NaN if the cell has no kernel run."""
    if "t" not in _KERN:
        t = pd.read_csv(os.path.join(ROOT, "results", "tables", "instance_metrics.csv"), usecols=["dataset", "model", "mseed", "explainer", "inst", "k", "budget", "cost_rows", "r_k", "ref_method"])
        _KERN["t"] = t[(t.explainer == "kernel") & (t.ref_method != "unbiased_ref")]
    t = _KERN["t"]; g = t[(t.dataset == dataset) & (t.model == model) & (t.mseed == mseed) & (t.inst == inst) & (t.k == k)].groupby("budget")[["cost_rows", "r_k"]].mean().sort_values("cost_rows")
    if len(g) < 2: return np.nan
    return float(np.interp(np.log(cost_rows), np.log(g.cost_rows.values), g.r_k.values))

def analyse_file(path, ks, deltas, eps_tol=0.1):
    z = np.load(path, allow_pickle=True)
    V, S, ref = z["values"], z["se"], z["ref"]; n, R, T, _, d = V.shape
    base = os.path.basename(path)[:-4]; dataset, model, sd = base.split("__"); mseed = int(sd[1:])
    B = int(z["bg_size"]); rows_per_t = int(z["batch_coalitions"]) * B
    rows = []
    for k in ks:
        if k >= d: continue
        truth_exact = lambda phi: M.topk_equal(phi, ref[:, None, :], k)           # phi (n,R,d)
        truth_eps = lambda phi: M.topk_eps_correct(phi, ref[:, None, :], k, 0.1)
        phi_t = V[:, :, :, 0, :]                                                      # (n,R,T,d)
        corr_t = np.stack([truth_exact(phi_t[:, :, t]) for t in range(T)], -1)       # (n,R,T)
        corr_eps_t = np.stack([truth_eps(phi_t[:, :, t]) for t in range(T)], -1)
        for delta in deltas:
            for rule, c in cert_rules(V, S, k, delta).items():
                t, cert = first_true(c)
                ii, rr = np.meshgrid(np.arange(n), np.arange(R), indexing="ij")
                ce = corr_t[ii, rr, t]; cee = corr_eps_t[ii, rr, t]
                dsets = np.stack([M.topk_mask(phi_t[ii, rr, t][i], k) for i in range(n)])  # (n,R,d)
                for i in range(n):
                    tm = int(round(t[i].mean()))                                      # fixed budget of the same mean cost
                    keys = dsets[i]
                    rows.append(dict(dataset=dataset, model=model, mseed=mseed, inst=i, k=k, delta=delta, rule=rule,
                                     R=R, n_cert=int(cert[i].sum()), n_cert_correct=int((ce[i] & cert[i]).sum()),
                                     n_cert_correct_eps=int((cee[i] & cert[i]).sum()),
                                     n_correct_all=int(ce[i].sum()), n_correct_eps_all=int(cee[i].sum()),
                                     mean_cost_rows=float(((t[i] + 1) * rows_per_t).mean()),
                                     fixed_matched_correct=float(corr_t[i, :, tm].mean()), fixed_matched_correct_eps=float(corr_eps_t[i, :, tm].mean()),
                                     fixed_matched_cost_rows=float((tm + 1) * rows_per_t),
                                     fixed_max_correct=float(corr_t[i, :, -1].mean()),
                                     kernel_matched_correct=kernel_matched(dataset, model, mseed, i, k, float(((t[i] + 1) * rows_per_t).mean())),
                                     deliv_agree=M.pair_agreement(phi_t[i, np.arange(R), t[i]], k)))
    return pd.DataFrame(rows)

def summarise(df, deltas):
    """Pooled and per-instance calibration; cluster bootstrap (2000) over (model seed, instance) clusters; CP interval kept for comparison (it treats runs as independent)."""
    out = []
    for (ds, mo, k, delta, rule), g in df.groupby(["dataset", "model", "k", "delta", "rule"]):
        nc, ncc, ncce = g.n_cert.sum(), g.n_cert_correct.sum(), g.n_cert_correct_eps.sum()
        lo, hi = M.clopper_pearson(int(ncc), int(nc)) if nc else (np.nan, np.nan)
        # instance-level calibration: instances with >= 10 certified runs
        gi = g[g.n_cert >= 10]; pi = gi.n_cert_correct / gi.n_cert
        # cluster bootstrap over (inst) for pooled P(correct | cert)
        rng = np.random.RandomState(0); gg = g.assign(cl=g.mseed * 100000 + g.inst); ids = gg.cl.unique(); bs = []
        cn = gg.groupby("cl").n_cert.sum(); cc = gg.groupby("cl").n_cert_correct.sum()      # cluster = (model seed, instance)
        for _ in range(2000):
            s = rng.randint(0, len(ids), len(ids)); c = cn.values[s].sum(); r = cc.values[s].sum()
            if c: bs.append(r / c)
        # clustered bounds (cluster = (model seed, instance); runs of one instance are not independent): (i) the fraction of instances with
        # >= 10 certified runs whose certified-run correctness is >= nominal, exact one-sided 95 % lower bound; (ii) a distribution-free lower bound on the pooled
        # P(correct | certified): the pooled failure rate is a mean of per-cluster failure rates <= the fraction of clusters with any certified failure, whose exact
        # one-sided 95 % upper bound gives pooled_lo_cluster = 1 - that bound (valid, conservative; 40 failure-free clusters give 0.928)
        cl_any = gg.groupby("cl")[["n_cert", "n_cert_correct"]].sum()
        has = (cl_any.n_cert > 0).values; anyfail = ((cl_any.n_cert - cl_any.n_cert_correct) > 0).values; ncl = int(has.sum()); nf = int((anyfail & has).sum())
        inst_ok = int((pi >= 1 - delta).sum()) if len(gi) else 0
        nbelow = int((pi < 1 - delta).sum()) if len(gi) else 0
        fb_hi = M.clopper_pearson(nbelow, len(gi))[1] if len(gi) else np.nan
        out.append(dict(dataset=ds, model=mo, k=k, delta=delta, rule=rule, n_inst=g.inst.nunique(), n_mseed=g.mseed.nunique(),
                        runs=int(g.R.sum()), cert_rate=nc / g.R.sum(), p_correct_given_cert=ncc / nc if nc else np.nan,
                        cp_lo=lo, cp_hi=hi, boot_lo=np.percentile(bs, 2.5) if bs else np.nan, boot_hi=np.percentile(bs, 97.5) if bs else np.nan,
                        p_correct_eps_given_cert=ncce / nc if nc else np.nan, nominal=1 - delta,
                        n_inst_cert10=len(gi), frac_inst_ge_nominal=inst_ok / len(gi) if len(gi) else np.nan, frac_inst_ge_nominal_lo95=cp_lower_1s(inst_ok, len(gi)),
                        n_clusters_cert=ncl, n_clusters_with_failure=nf, pooled_lo_cluster=(1 - float(_beta.ppf(0.95, nf + 1, ncl - nf))) if (ncl and nf < ncl) else 0.0,
                        boot_lo95_1s=np.percentile(bs, 5) if bs else np.nan, frac_inst_below_nominal=float((pi < 1 - delta).mean()) if len(gi) else np.nan, frac_inst_below_cp_hi=fb_hi,
                        worst_decile_inst=float(np.quantile(pi, 0.1)) if len(gi) else np.nan,
                        mean_cost_rows=g.mean_cost_rows.mean(), fixed_matched_correct=g.fixed_matched_correct.mean(),
                        fixed_matched_correct_eps=g.fixed_matched_correct_eps.mean(), fixed_max_correct=g.fixed_max_correct.mean(),
                        kernel_matched_correct=g.kernel_matched_correct.mean(), cert_and_correct=ncc / g.R.sum(),
                        deliv_agree=g.deliv_agree.mean()))
    return pd.DataFrame(out)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, nargs="+", default=[1, 3, 5]); ap.add_argument("--delta", type=float, nargs="+", default=[0.05, 0.2])
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(ROOT, "results", "e5", "*.npz")))
    if not files: sys.exit("no E5 trajectories yet")
    df = pd.concat([analyse_file(f, a.k, a.delta) for f in files], ignore_index=True)
    os.makedirs(os.path.join(ROOT, "results", "tables"), exist_ok=True)
    df.to_csv(os.path.join(ROOT, "results", "tables", "e5_instance.csv"), index=False)
    sm = summarise(df, a.delta); sm.to_csv(os.path.join(ROOT, "results", "tables", "e5_summary.csv"), index=False)
    pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
    print(sm[["dataset", "model", "k", "delta", "rule", "cert_rate", "p_correct_given_cert", "cp_lo", "cp_hi", "nominal",
              "frac_inst_below_nominal", "mean_cost_rows", "fixed_matched_correct"]].round(3).to_string())

if __name__ == "__main__":
    main()
