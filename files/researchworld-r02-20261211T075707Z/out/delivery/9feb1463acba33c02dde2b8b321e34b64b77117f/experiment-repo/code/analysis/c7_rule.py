"""C7 (DESIGN.md addendum C, section 7): a decision rule for lambda validated on held-out regimes.

Regret of choosing lambda in cell c: R_c(lambda) = Ebar_c(lambda) - min_lambda' Ebar_c(lambda'), with Ebar_c the mean over
replications of log_eff_massmatched at m_{1/2} (raw score, split calibration), lambda in {0, 1/4, 1/2, 3/4, 1}.
Rule class: stump on the boundary-mass level b (b_real_mean of the cell): lambda_lo if b <= tau else lambda_hi, tau in the midpoints
of the b levels of the training cells, fitted by minimum mean training regret (ties: smallest tau, lambda_lo, lambda_hi).
Comparators: N0 (always 0), N1 (always 1), NH (always 1/2), NF (single fixed lambda minimising the training mean regret).
Primary validation: leave-one-generator-out; secondary: leave-one-b-level-out. Uncertainty: bootstrap over replications within every
cell (B = 2000), re-fitting rule and NF inside each bootstrap sample.
usage: python3 code/analysis/c7_rule.py results/tidy results/ [results/tidy_k10]"""
import sys, os, itertools, zlib
import numpy as np, pandas as pd

LAMS = [0.0, 0.25, 0.5, 0.75, 1.0]
FAM = {l: f"alpha_power_lam{l:g}" for l in LAMS}
B = 2000


def load(path, fail_rule=0.30):
    v = pd.read_parquet(os.path.join(path, "volume.parquet"))
    v = v[(v.reference_measure == "lam_half") & (v.score_scale == "raw") & (v.calibration == "split")]
    v = v[v.score_family.isin(FAM.values())].copy()
    v["lam"] = v.score_family.str.replace("alpha_power_lam", "").astype(float)
    cells = ["generator", "b_target", "n_cal"]
    E = v.pivot_table(index=cells + ["rep"], columns="lam", values="log_eff_massmatched")
    fail = v.groupby(cells + ["lam"]).vol_fail_fraction.mean().unstack()
    b = v.groupby(cells).b_real_mean if False else v.groupby(cells).b_real.mean()
    keys = list(E.index.droplevel("rep").unique())
    reps = E.groupby(level=cells).size().unique()
    assert len(reps) == 1, reps
    A = np.stack([E.loc[k].values for k in keys])        # (cells, reps, lam)
    return keys, A, fail.loc[keys].values, b.loc[keys].values, E.columns.values


def regret(Ebar):  # (cells, lam)
    return Ebar - np.nanmin(Ebar, axis=1, keepdims=True)


def fit_stump(Rtr, btr, lams_idx):
    """Rtr (cells, lam) regrets, btr (cells,) b values; returns (tau, i_lo, i_hi)."""
    lv = np.unique(np.round(btr, 6))
    # levels: group cells by nominal level via clustering of b (sorted unique rounded to 2 decimals)
    lev = np.unique(np.round(btr, 1)) if False else None
    order = np.sort(btr)
    # b levels: cells of the same b_target have b_real_mean within 0.02; cut at gaps > 0.02
    gaps = np.where(np.diff(order) > 0.02)[0]
    groups = np.split(order, gaps + 1)
    means = np.array([g.mean() for g in groups])
    taus = (means[:-1] + means[1:]) / 2 if len(means) > 1 else np.array([np.inf])
    best = None
    for tau in taus:
        lo_m, hi_m = btr <= tau, btr > tau
        for il in lams_idx:
            for ih in lams_idx:
                m = (Rtr[lo_m, il].sum() + Rtr[hi_m, ih].sum()) / len(btr)
                if best is None or m < best[0] - 1e-12:
                    best = (m, tau, il, ih)
    return best[1:]


def fit_fixed(Rtr, lams_idx):
    m = [Rtr[:, i].mean() for i in lams_idx]
    return lams_idx[int(np.argmin(m))]


def evaluate(Ebar, b, folds, lams_idx):
    """returns dict method -> (cells,) regret on held-out cells (each cell held out once) and the fitted rules."""
    R = regret(Ebar)
    out = {k: np.full(len(b), np.nan) for k in ("rule", "N0", "N1", "NH", "NF")}
    pick = {k: np.full(len(b), np.nan) for k in ("rule", "NF")}
    fits = []
    for f, te in folds:
        tr = np.setdiff1d(np.arange(len(b)), te)
        tau, il, ih = fit_stump(R[tr], b[tr], lams_idx)
        nf = fit_fixed(R[tr], lams_idx)
        lam_rule = np.where(b[te] <= tau, il, ih)
        out["rule"][te] = R[te, lam_rule]
        out["N0"][te] = R[te, 0]; out["N1"][te] = R[te, 4]; out["NH"][te] = R[te, 2]; out["NF"][te] = R[te, nf]
        pick["rule"][te] = lam_rule; pick["NF"][te] = nf
        fits.append(dict(fold=f, tau=tau, lam_lo=LAMS[il], lam_hi=LAMS[ih], lam_fixed=LAMS[nf], n_train=len(tr)))
    return out, pick, fits


def make_folds(keys, mode, b):
    gens = np.array([k[0] for k in keys])
    if mode == "logo":
        return [(g, np.where(gens == g)[0]) for g in sorted(set(gens))]
    lev = np.array([round(k[1], 2) for k in keys])   # nominal b level (the realised b_target differs by generator in the 3rd digit)
    return [(f"b{l}", np.where(lev == l)[0]) for l in sorted(set(lev))]


def main(tidy, outdir, tidy10=None):
    keys, A, fail, b, lam_cols = load(tidy)
    assert list(lam_cols) == LAMS, lam_cols
    ncell, nrep, _ = A.shape
    keep = (fail <= 0.30).all(1)
    print("cells", ncell, "reps", nrep, "dropped by the 30% rule:", int((~keep).sum()), flush=True)
    keys = [k for k, kp in zip(keys, keep) if kp]; A, b = A[keep], b[keep]
    lams_idx = list(range(len(LAMS)))
    rng = np.random.default_rng(zlib.crc32(b"c7|bootstrap"))
    summary, cellrows, fitrows = [], [], []
    for mode in ("logo", "lobo"):
        folds = make_folds(keys, mode, b)
        Ebar = A.mean(1)
        out, pick, fits = evaluate(Ebar, b, folds, lams_idx)
        # bootstrap over replications within every cell
        boot = {k: [] for k in out}
        for _ in range(B):
            idx = rng.integers(0, nrep, size=(len(keys), nrep))
            Eb = np.take_along_axis(A, idx[:, :, None], axis=1).mean(1)
            o, _, _ = evaluate(Eb, b, folds, lams_idx)
            for k in o: boot[k].append(o[k].mean())
        boot = {k: np.array(v) for k, v in boot.items()}
        for k in out:
            lo, hi = np.percentile(boot[k], [2.5, 97.5])
            row = dict(validation=mode, method=k, mean_regret=out[k].mean(), lo=lo, hi=hi, n_cells=len(keys),
                       share_within_0_05=float((out[k] <= 0.05).mean()))
            if k != "rule":
                d = boot["rule"] - boot[k]
                row.update(rule_minus_this=out["rule"].mean() - out[k].mean(), diff_lo=np.percentile(d, 2.5), diff_hi=np.percentile(d, 97.5))
            summary.append(row)
        for f in fits: fitrows.append(dict(validation=mode, **f))
        for i, k in enumerate(keys):
            cellrows.append(dict(validation=mode, generator=k[0], b_target=k[1], n_cal=k[2], b_real_mean=b[i],
                                 best_lam=LAMS[int(np.argmin(Ebar[i]))], rule_lam=LAMS[int(pick["rule"][i])],
                                 fixed_lam=LAMS[int(pick["NF"][i])], **{f"regret_{m}": out[m][i] for m in out},
                                 **{f"Ebar_lam{l:g}": Ebar[i, j] for j, l in enumerate(LAMS)}))
    S = pd.DataFrame(summary)
    S.to_csv(os.path.join(outdir, "c7_rule.csv"), index=False)
    pd.DataFrame(fitrows).to_csv(os.path.join(outdir, "c7_folds.csv"), index=False)
    C = pd.DataFrame(cellrows); C.to_csv(os.path.join(outdir, "c7_cells.csv"), index=False)
    G = C[C.validation == "logo"].groupby("generator")[[f"regret_{m}" for m in ("rule", "N0", "N1", "NH", "NF")]].mean()
    G.to_csv(os.path.join(outdir, "c7_by_generator.csv"))
    print(G.round(4).to_string())
    p = S[S.validation == "logo"].set_index("method")
    sup = all(p.loc[m, "diff_hi"] < 0 for m in ("N0", "N1", "NF"))
    print(S.round(4).to_string())
    print("PRIMARY VERDICT (leave-one-generator-out; CI of regret(rule) - regret(N0, N1, NF) all < 0):",
          "C7 supported" if sup else "no rule beats a default")
    # rule fitted on all cells, for the case studies and the K = 10 transfer
    R = regret(A.mean(1)); tau, il, ih = fit_stump(R, b, lams_idx)
    full = dict(tau=tau, lam_lo=LAMS[il], lam_hi=LAMS[ih], lam_fixed=LAMS[fit_fixed(R, lams_idx)])
    pd.DataFrame([full]).to_csv(os.path.join(outdir, "c7_rule_full.csv"), index=False)
    print("rule fitted on all K = 3 cells:", full)
    # best lambda by n_cal (n_cal is not a feature of the rule)
    print(C[C.validation == "logo"].groupby(["generator", "b_target", "n_cal"]).best_lam.first().unstack().to_string())
    if tidy10:
        v10 = pd.read_parquet(os.path.join(tidy10, "volume.parquet"))
        v10 = v10[(v10.reference_measure == "lam_half") & (v10.score_scale == "raw") & (v10.calibration == "split")
                  & v10.score_family.isin(FAM.values())].copy()
        v10["lam"] = v10.score_family.str.replace("alpha_power_lam", "").astype(float)
        cl = ["generator", "b_target", "n_cal"]
        M10 = v10.groupby(cl + ["lam"]).log_eff_massmatched.mean().unstack()      # mean over replications with a defined efficiency
        F10 = v10.groupby(cl + ["lam"]).vol_fail_fraction.mean().unstack()
        N10 = v10.groupby(cl + ["lam"]).log_eff_massmatched.count().unstack()
        b10 = v10.groupby(cl).b_real.mean()
        rows = []
        for k in M10.index:
            ok = [l for l in LAMS if l in M10.columns and F10.loc[k, l] <= 0.30 and N10.loc[k, l] >= 20]
            if 0.0 not in ok: continue
            E10 = {l: M10.loc[k, l] for l in ok}
            best = min(E10, key=E10.get)
            lam = full["lam_lo"] if b10[k] <= full["tau"] else full["lam_hi"]
            rows.append(dict(generator=k[0], b_target=k[1], n_cal=k[2], b_real_mean=b10[k], evaluable_lams=",".join(f"{l:g}" for l in ok),
                             best_lam_evaluable=best, rule_lam=lam, rule_evaluable=lam in E10,
                             regret_rule=(E10[lam] - E10[best]) if lam in E10 else np.nan,
                             regret_N0=E10[0.0] - E10[best]))
        pd.DataFrame(rows).to_csv(os.path.join(outdir, "c7_k10_transfer.csv"), index=False)
        print(pd.DataFrame(rows).round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
