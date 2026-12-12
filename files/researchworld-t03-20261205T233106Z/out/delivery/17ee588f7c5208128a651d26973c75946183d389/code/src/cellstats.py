"""Per-cell evaluation of one repeat-run grid (dataset x model x explainer x protocol): instance adequacy under the
primary criterion and its variants, CI-based verdicts, nulls, equal-cost alternatives, margin/SE, bias vs noise.
All definitions are in PREREG.md (sections 2 and Changes). Pure functions of the run arrays, the reference and
the setup record; no I/O."""
import numpy as np
import analysis as A, metrics as M, shapley as S

# Variants of the instance-adequacy criterion (cell verdict recomputed under each; "robust" = same verdict under the
# cap / k / probability families). name -> (metric key(s), threshold, instance probability threshold)
VARIANTS = {
    "main": dict(cap="cap3", thr=0.95, sign=True, p=0.90),
    "cap90": dict(cap="cap3", thr=0.90, sign=True, p=0.90),
    "cap99": dict(cap="cap3", thr=0.99, sign=True, p=0.90),
    "k1": dict(cap="cap1", thr=0.95, sign=True, p=0.90),
    "k5": dict(cap="cap5", thr=0.95, sign=True, p=0.90),
    "k10": dict(cap="cap10", thr=0.95, sign=True, p=0.90),            # column level (d >> 10): Cap_10 beside Cap_3
    "p50": dict(cap="cap3", thr=0.95, sign=True, p=0.50),
    "p99": dict(cap="cap3", thr=0.95, sign=True, p=0.99),
    "caponly": dict(cap="cap3", thr=0.95, sign=False, p=0.90),
    "ov3": dict(cap="ov3", thr=1.0 - 1e-9, sign=False, p=0.90),       # metric ablation: identical top-3 set
    "rbo": dict(cap="rbo", thr=0.90, sign=False, p=0.90),             # metric ablation: RBO(p=.9) >= 0.90
    "l2": dict(cap="rel_l2", thr=0.10, sign=False, p=0.90, le=True),  # secondary explanation-level: rel-L2 <= 0.10
}
ROBUST_FAMILY = ("main", "cap90", "cap99", "k1", "k5", "p50", "p99")   # k10 reported beside, not in the family


def run_flags(res, v):
    """Per-run adequacy under variant v: (n,B,R) bool."""
    x = res[v["cap"]]
    ok = (x <= v["thr"] + 1e-12) if v.get("le") else (x >= v["thr"] - 1e-12)
    if v["sign"]:
        ok = ok & (res["sign_err"] == 0)
    return ok


def inst_adequate(flags, p):
    """flags (n,B,R) -> p_i (n,B), adequate (n,B): share of runs adequate >= p."""
    pi = flags.mean(-1)
    return pi, pi >= p - 1e-9


def frac_ci(adq, strat, seed):
    """Adequate fraction with stratified-bootstrap CI -> (f, lo, hi, verdict)."""
    f = float(adq.mean())
    lo, hi = A.boot_strat(adq.astype(float), strat, seed=seed)
    return f, lo, hi, A.verdict(lo, hi)


def avg_runs(phi, j):
    """phi (n,R,d) runs at one budget -> (n,R//j,d): averages of j disjoint runs (equal total cost: j runs at B/j)."""
    n, R, d = phi.shape
    g = R // j
    return phi[:, :g * j].reshape(n, g, j, d).mean(2)


def top_gap(phi, k=3):
    """|phi|_(k) - |phi|_(k+1), over the last axis."""
    s = -np.sort(-np.abs(phi), -1)
    return s[..., k - 1] - s[..., k]


def global_null(ref):
    """Global-ranking null: the model's mean-|phi*| over the instance pool used as the 'run' of every instance."""
    g = np.abs(ref).mean(0)
    return M.cap_k(np.broadcast_to(g, ref.shape), ref, 3)


def random_null(ref, n_perm=400, seed=0):
    """Random-ranking null: probability (over random rankings) that Cap_3 >= 0.95, per instance."""
    rng = np.random.default_rng(seed)
    n, d = ref.shape
    out = np.zeros(n)
    for _ in range(n_perm):
        sc = rng.random((n, d))
        out += M.cap_k(sc, ref, 3) >= A.CAP_THR - 1e-12
    return out / n_perm


def evaluate_cell(R, rec, proto, lim=None, seed=0):
    """R: A.load_runs dict; rec: setup record; lim: optional dict(inst (nl,), phi (nl,d)) = phi_lim for shap_default.
    Returns (summary rows (list of dict), per-instance rows (list of dict), strata summary rows)."""
    phi, grid, inst = R["phi"], R["grid"], R["inst"]
    n, G, nR, d = phi.shape
    ref = (rec["phiF"] if proto == "F" else rec["phiR"])[inst]
    strat = rec["stratum"][inst]
    valid = np.isfinite(ref).all(1)
    if not valid.all():            # instances with no valid reference are excluded (reported via n_inst_excluded)
        phi, ref, strat, inst = phi[valid], ref[valid], strat[valid], inst[valid]
        R = dict(R, rows=R["rows"][valid], secs=R["secs"][valid]); n = phi.shape[0]
    res = A.run_metrics(phi, ref)
    flags = {k: run_flags(res, v) for k, v in VARIANTS.items()}
    pi, adq = {}, {}
    for k, v in VARIANTS.items():
        pi[k], adq[k] = inst_adequate(flags[k], v["p"])
    d_default = int(grid[-1])      # the last grid point of every grid is the shap library default (run_grid.GRIDS)
    assert d_default == S.library_default_m(d), (d, d_default)
    exact_default = d <= 11
    kind = rec["kindF"] if proto == "F" else rec["kindR"]
    # nulls (budget independent)
    gn = global_null(ref); rn = random_null(ref, seed=seed)
    # oracle margin / pooled SE (over runs) of the top-4 of phi*
    gap_star = top_gap(ref, 3)                                    # (n,)
    top4 = np.argsort(-np.abs(ref), -1)[:, :4]
    var_runs = phi.var(2, ddof=1)                                 # (n,G,d)
    se_pool = np.sqrt(np.take_along_axis(var_runs, top4[:, None, :], -1).mean(-1))     # (n,G)
    gap_obs = top_gap(phi, 3).mean(2)                             # (n,G) mean over runs of the single run's own gap
    # reference-limit entries (shap_default only)
    lim_ok = lim is not None
    if lim_ok:
        pos = {int(i): a for a, i in enumerate(inst)}
        sel = np.array([pos.get(int(i), -1) for i in lim["inst"]]); keep = sel >= 0
        sel_i = sel[keep]; lim_phi = lim["phi"][keep]
        res_lim = A.run_metrics(phi[sel_i], lim_phi)
        fl_lim = run_flags(res_lim, VARIANTS["main"]); pl_lim, ad_lim = inst_adequate(fl_lim, 0.90)
        star_vs_lim = M.all_vs_ref(lim_phi, ref[sel_i])
        lim_adq = ((star_vs_lim["cap3"] >= A.CAP_THR - 1e-12) & (star_vs_lim["sign_err"] == 0))
    # equal-cost alternatives: j runs at B/j averaged
    gl = {int(m): a for a, m in enumerate(grid)}
    eq = {}
    for j in (2, 4):
        for a, m in enumerate(grid):
            h = gl.get(int(m) // j) if int(m) % j == 0 else None
            if h is None or int(m) // j * j != int(m): continue
            av = avg_runs(phi[:, h], j)                           # (n,G',d)
            r_ = A.run_metrics(av[:, None], ref)
            fl = run_flags(r_, VARIANTS["main"])[:, 0]            # (n,G')
            p_, ad_ = fl.mean(-1), fl.mean(-1) >= 0.90 - 1e-9
            e = dict(adq=ad_, p=p_, rows=j * float(R["rows"][:, h].mean()), n_avg=av.shape[1])
            if lim_ok:
                r2 = A.run_metrics(av[sel_i][:, None], lim_phi)
                fl2 = run_flags(r2, VARIANTS["main"])[:, 0]
                e["adq_lim"] = fl2.mean(-1) >= 0.90 - 1e-9
            if j == 2:                                           # observable margin/SE of the split-half run
                a_, b_ = phi[:, h, 0:2 * (nR // 2):2], phi[:, h, 1:2 * (nR // 2):2]
                run = (a_ + b_) / 2; half_sd = np.abs(a_ - b_) / 2
                t4 = np.argsort(-np.abs(run), -1)[..., :4]
                se_sh = np.sqrt(np.take_along_axis(half_sd ** 2, t4, -1).mean(-1))
                e["margin_obs_sh"] = top_gap(run, 3)
                e["se_sh"] = se_sh
                e["ratio_obs_sh"] = np.median(top_gap(run, 3) / np.maximum(se_sh, 1e-12), 1)
            eq[(j, a)] = e
    # per-instance rows and summary
    inst_rows, sums, sums_strat = [], [], {"random": [], "boundary": []}
    for a, m in enumerate(grid):
        rows_B = float(R["rows"][:, a].mean())
        base = dict(m=int(m), rows_B=rows_B, secs=float(R["secs"][:, a].mean()), is_default=int(int(m) == d_default),
                    exact_by_construction=int(int(m) == d_default and exact_default))
        row = dict(base, n_inst=n, n_random=int((strat == 0).sum()), n_boundary=int((strat == 1).sum()), R=nR, d=d,
                   scale=rec["scale"], ref_kind=kind, auc=rec["auc"])
        for k in VARIANTS:
            f, lo, hi, vd = frac_ci(adq[k][:, a], strat, seed + a)
            if k == "main":
                row.update(frac_adequate=f, ci_lo=lo, ci_hi=hi, verdict=vd)
            else:
                row.update({f"frac_{k}": f, f"verdict_{k}": vd})
                if k == "l2": row.update(frac_l2_lo=lo, frac_l2_hi=hi)
        fam = {row["verdict"]} | {row[f"verdict_{k}"] for k in ROBUST_FAMILY if k != "main"}
        row["robust"] = int(len(fam) == 1)
        # tail: mean adequacy probability of the worst 10% of instances
        pm = np.sort(pi["main"][:, a]); nt = max(1, int(np.ceil(0.1 * n)))
        row.update(tail10_mean_p=float(pm[:nt].mean()), mean_p_inst=float(pm.mean()))
        row["null_global_frac_adequate"] = float((gn >= A.CAP_THR - 1e-12).mean())
        row["null_global_mean_cap3"] = float(gn.mean())
        row["null_random_mean_prob_cap3_pass"] = float(rn.mean())
        row["null_random_frac_adequate"] = float((rn >= 0.9).mean())
        row["null_global_adequate_and_run_adequate_caponly"] = float((adq["caponly"][:, a]).mean())
        for j in (2, 4):
            e = eq.get((j, a))
            if e is None: continue
            f, lo, hi, vd = frac_ci(e["adq"], strat, seed + 100 + a)
            row.update({f"eqcost{j}_frac_adequate": f, f"eqcost{j}_ci_lo": lo, f"eqcost{j}_ci_hi": hi,
                        f"eqcost{j}_verdict": vd, f"eqcost{j}_rows": e["rows"], f"eqcost{j}_n_avg": e["n_avg"]})
        row["eqcost_frac_adequate"] = row.get("eqcost2_frac_adequate", np.nan)   # name read by the Fig 2 generator
        for k in ("cap3", "cap1", "cap5", "cap10", "top1", "ov3", "rbo", "cos", "rel_l2", "cos_res", "rel_l2_res", "sign_err"):
            row[k] = float(res[k][:, a].mean())
        # reproducibility between disjoint run pairs (r, r+1)
        ra, rb = phi[:, a, 0:2 * (nR // 2):2], phi[:, a, 1:2 * (nR // 2):2]
        rep = M.all_vs_ref(ra, rb)
        for k in ("top1", "ov3", "rbo", "cap3"): row["rep_" + k] = float(rep[k].mean())
        # noise vs deterministic bias (C6): relative spread of runs around their mean; relative error of the repeat mean
        nrm = np.linalg.norm(ref, axis=1)
        mean_phi = phi[:, a].mean(1)
        noise2 = ((phi[:, a] - mean_phi[:, None]) ** 2).sum(-1).sum(1) / (nR - 1) / nrm ** 2
        bias2 = (((mean_phi - ref) ** 2).sum(-1) / nrm ** 2 - noise2 / nR).clip(min=0)
        row.update(c6_noise_rel=float(np.sqrt(noise2).mean()), c6_bias_rel=float(np.sqrt(bias2).mean()),
                   c6_total_rel=float(res["rel_l2"][:, a].mean()),
                   c6_cap3_of_repeat_mean=float(M.cap_k(mean_phi, ref, 3).mean()))
        row["median_margin_over_se_oracle"] = float(np.median(gap_star / np.maximum(se_pool[:, a], 1e-12)))
        if lim_ok:
            fl_, lo_, hi_, vd_ = frac_ci(ad_lim[:, a], strat[sel_i], seed + 200 + a)
            row.update(lim_n_inst=int(len(sel_i)), lim_frac_adequate=fl_, lim_ci_lo=lo_, lim_ci_hi=hi_, lim_verdict=vd_,
                       lim_vs_star_frac_adequate=float(lim_adq.mean()), lim_vs_star_cap3=float(star_vs_lim["cap3"].mean()),
                       lim_vs_star_rel_l2=float(star_vs_lim["rel_l2"].mean()), lim_m=int(lim["m"]), lim_runtorun_rel_spread=lim.get("spread", float("nan")))
            e = eq.get((2, a))
            if e is not None and "adq_lim" in e:
                row["eqcost2_lim_frac_adequate"] = float(e["adq_lim"].mean())
        sums.append(row)
        for sname, sv in (("random", 0), ("boundary", 1)):
            mk = strat == sv
            if not mk.any(): continue
            r2 = dict(base, stratum=sname, n_inst=int(mk.sum()), R=nR, d=d, scale=rec["scale"], ref_kind=kind)
            for k in ("main", "l2", "cap99", "caponly"):
                f, lo, hi, vd = frac_ci(adq[k][mk, a], strat[mk], seed + 300 + a)
                suff = "" if k == "main" else "_" + k
                r2.update({f"frac_adequate{suff}": f, f"ci_lo{suff}": lo, f"ci_hi{suff}": hi, f"verdict{suff}": vd})
            r2["null_global_frac_adequate"] = float((gn[mk] >= A.CAP_THR - 1e-12).mean())
            e = eq.get((2, a))
            if e is not None:
                f, lo, hi, vd = frac_ci(e["adq"][mk], strat[mk], seed + 400 + a)
                r2.update(eqcost2_frac_adequate=f, eqcost2_ci_lo=lo, eqcost2_ci_hi=hi, eqcost2_verdict=vd)
            sums_strat[sname].append(r2)
        for i in range(n):
            ir = dict(inst=int(inst[i]), stratum=int(strat[i]), prob=float(rec["prob"][inst[i]]), m=int(m), rows_B=rows_B,
                      is_default=base["is_default"], p_adequate=float(pi["main"][i, a]), adequate=int(adq["main"][i, a]),
                      p_adequate_l2=float(pi["l2"][i, a]), mean_cap3=float(res["cap3"][i, a].mean()),
                      mean_top1=float(res["top1"][i, a].mean()), mean_rbo=float(res["rbo"][i, a].mean()),
                      mean_cos=float(res["cos"][i, a].mean()), mean_rel_l2=float(res["rel_l2"][i, a].mean()),
                      mean_cos_res=float(res["cos_res"][i, a].mean()), mean_rel_l2_res=float(res["rel_l2_res"][i, a].mean()),
                      null_global_cap3=float(gn[i]), margin_oracle=float(gap_star[i]), se_pooled=float(se_pool[i, a]),
                      margin_obs_single=float(gap_obs[i, a]),
                      n_material=int((np.abs(ref[i]) >= 0.10 * np.abs(ref[i]).sum()).sum()), mean_cap10=float(res["cap10"][i, a].mean()))
            e = eq.get((2, a))
            if e is not None:
                ir.update(eqcost2_p_adequate=float(e["p"][i]), eqcost2_margin_obs=float(e["margin_obs_sh"][i].mean()),
                          eqcost2_se_splithalf=float(e["se_sh"][i].mean()), eqcost2_ratio_obs=float(e["ratio_obs_sh"][i]))
            inst_rows.append(ir)
    return sums, inst_rows, sums_strat["random"] + sums_strat["boundary"]
