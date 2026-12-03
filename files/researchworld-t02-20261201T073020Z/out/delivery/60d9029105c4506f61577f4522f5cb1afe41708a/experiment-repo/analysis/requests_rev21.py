"""Quantities the outline (rev 21) asked of analysis after the final pass; computed from tables/runs.csv with the arms and resampling of analysis.claims_v2b / claims_v2c.
usage: python -m analysis.requests_rev21 --runs tables/runs.csv --out DIR [--reps 1000]
Status of each part:
  c8_position   verdict of prereg v2b C8 (frozen rule, applied as written) + per-d CIs of f_hi,43 - f_hi,53, delta_43 - delta_53 (independent resampling, as v2b says).
                Confirmatory (p=43 arm); the p=53 side is the exploratory arm.
  delta_ws_std  S3: delta_ws - delta_std. Not a frozen statistic (v2b/v2c give no number for it; the outline's S3 row asked for 'the CI of the difference'): exploratory.
                (a) matched cells: same d, same n grid (WS_N_EXT), same seeds 3000-3005, paired-seed resampling; (b) each arm on its own n grid, std53 on all 10 seeds, independent resampling.
  c11_decomp    post-hoc decomposition slope(n_hi on knob) = (m_val - m_fit)/a with the measured mechanism slopes (m_val, m_fit) of claims_v2c c11 and a = -dln t_val95/dln n at d=64
                from the base-level runs (jointly resampled); exploratory (the decomposition was written after the c11 numbers were seen)."""
import argparse, json, os
import numpy as np, pandas as pd
from analysis.boundaries import delta_runs, n_hi_runs
from analysis.claims_v2b import arms, resample, resample_paired, ci, PAIR_SEEDS, WS_D
from analysis.claims_v2c import WS_N_EXT, cell_med, fe_slope, knob_arm


def c8_position(A, reps, rng):
    s, p = A["std53"], A["p43"]
    def stats(a, b):
        ha, hb = n_hi_runs(a), n_hi_runs(b)
        da, _ = delta_runs(a); db, _ = delta_runs(b)
        shared = sorted(set(ha) & set(hb))
        fd = {d: (hb[d][0] - ha[d][0]) / 1.0 if ha[d][1] == hb[d][1] == "crossing" else np.nan for d in shared}      # n_hi difference (p=43 minus 53)
        ff = {d: hb[d][0] / 43 ** 2 - ha[d][0] / 53 ** 2 if ha[d][1] == hb[d][1] == "crossing" else np.nan for d in shared}
        # delta over the shared widths only
        dsh = [d for d in shared if ha[d][1] == hb[d][1] == "crossing"]
        sa = np.polyfit(np.log(dsh), np.log([ha[d][0] for d in dsh]), 1)[0] if len(dsh) >= 3 else np.nan
        sb = np.polyfit(np.log(dsh), np.log([hb[d][0] for d in dsh]), 1)[0] if len(dsh) >= 3 else np.nan
        return dict(delta_53=da, delta_43=db, diff=db - da, delta_53_shared=sa, delta_43_shared=sb, diff_shared=sb - sa, **{f"df_hi@{d}": v for d, v in ff.items()})
    est = stats(s, p); B = {k: [] for k in est}
    for _ in range(reps):
        r = stats(resample(s, rng), resample(p, rng))
        for k in est: B[k].append(r.get(k, np.nan))
    out = {k: dict(est=v, ci=list(ci(B[k]))) for k, v in est.items()}
    dfs = {int(k.split("@")[1]): v["est"] for k, v in out.items() if k.startswith("df_hi@")}
    exceed = sorted(d for d, v in dfs.items() if np.isfinite(v) and abs(v) > 0.10)
    d43 = out["delta_43"]["ci"]; dd = out["diff"]["ci"]
    rule = dict(delta_supported=bool(np.isfinite(d43[1]) and d43[1] < 0.5 and dd[0] <= 0 <= dd[1]), widths_exceeding_0p10=exceed, n_shared_crossing=sum(bool(np.isfinite(v)) for v in dfs.values()))
    if len(exceed) == 0 and rule["delta_supported"]: v = "supported"
    elif len(exceed) >= 2: v = "same shape in d, not same position in f (p-dependent)"
    elif rule["delta_supported"]: v = "delta clause met; f-position clause fails at one width (|diff| > 0.10 at d=%s): not 'supported' as written, p-dependence clause (>= 2 widths) not triggered" % exceed
    else: v = "delta clause not met"
    out["rule"] = rule; out["verdict"] = v
    return out


def delta_ws_std(A, reps, rng):
    w, sm = A["ws"], A["std_ws_cells"]; ss = A["std53"][A["std53"].d_model.isin(WS_D)]
    def dl(z): return delta_runs(z)[0]
    out = {}
    est = (dl(w), dl(sm)); b = [[], [], []]
    for _ in range(reps):
        bw, bs = resample_paired([w, sm], rng); x, y = dl(bw), dl(bs); b[0].append(x); b[1].append(y); b[2].append(x - y)
    out["matched_cells_paired"] = dict(delta_ws=est[0], delta_ws_ci=list(ci(b[0])), delta_std=est[1], delta_std_ci=list(ci(b[1])), diff=est[0] - est[1], diff_ci=list(ci(b[2])),
                                        n_cross_d=[delta_runs(w)[1], delta_runs(sm)[1]], d=sorted(set(w.d_model)), n_values=list(WS_N_EXT))
    est = (dl(w), dl(ss)); b = [[], []]
    for _ in range(reps):
        x, y = dl(resample(w, rng)), dl(resample(ss, rng)); b[0].append(x); b[1].append(x - y)
    out["own_grids_independent"] = dict(delta_ws=est[0], delta_std=est[1], diff=est[0] - est[1], diff_ci=list(ci(b[1])), n_cross_d=[delta_runs(w)[1], delta_runs(ss)[1]], d_std=sorted(set(ss.d_model)))
    return out


def a_from_base(df, d):
    """a = -dln t_val95/dln n at width d, Kaplan-Meier cell medians, fixed effect per d (a single d here)."""
    c = cell_med(df[df.d_model == d], "t_val95"); return -fe_slope(c, "n_train", "d_model")


def c11_decomp(R, knob, levels, base, d, reps, rng, a_frozen=3.77):
    fr = knob_arm(R, knob, levels, base, d); lv = list(levels); basei = lv.index(base); x = np.log(lv)
    def mech(z, col):
        zz = z.copy(); zz["m"] = zz[col]; return fe_slope(zz, "k", "n_train")
    def stats(dfs):
        al = pd.concat([z.assign(k=l) for z, l in zip(dfs, lv)])
        mt, mv = mech(al[al.t_train99.notna()], "t_train99"), mech(al[al.t_val95.notna()], "t_val95")
        a = a_from_base(dfs[basei], d); sl = np.polyfit(x, np.log([n_hi_runs(z)[d][0] for z in dfs]), 1)[0]
        return dict(m_fit=mt, m_val=mv, a=a, measured=sl, pred_a_frozen=(mv - mt) / a_frozen, pred_a_base=(mv - mt) / a if a else np.nan)
    est = stats([fr[l] for l in lv]); B = {k: [] for k in est}
    for _ in range(reps):
        r = stats(resample_paired([fr[l] for l in lv], rng))
        for k in est: B[k].append(r[k])
    out = {k: dict(est=v, ci=list(ci(B[k]))) for k, v in est.items()}
    out["a_frozen"] = a_frozen; out["levels"] = lv
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--runs", default="tables/runs.csv"); ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=1000); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--only", default="c8_position,delta_ws_std,c11_decomp"); a = ap.parse_args()
    R = pd.read_csv(a.runs); A = arms(R, WS_N_EXT); rng = np.random.default_rng(a.seed); os.makedirs(a.out, exist_ok=True); res = {}; only = set(a.only.split(","))
    if "c8_position" in only: res["c8_position"] = c8_position(A, a.reps, rng)
    if "delta_ws_std" in only: res["delta_ws_std"] = delta_ws_std(A, a.reps, rng)
    if "c11_decomp" in only:
        res["c11_decomp_wd"] = c11_decomp(R, "wd", (0.5, 1.0, 2.0), 1.0, 64, a.reps, rng)
        res["c11_decomp_lr"] = c11_decomp(R, "lr", (1.5e-3, 3e-3, 6e-3), 3e-3, 64, a.reps, rng)
    json.dump(res, open(f"{a.out}/requests_rev21_{'_'.join(sorted(only))}.json", "w"), indent=1, default=float); print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
