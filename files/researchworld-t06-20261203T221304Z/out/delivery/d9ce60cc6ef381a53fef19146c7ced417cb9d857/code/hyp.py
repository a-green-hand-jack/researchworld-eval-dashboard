"""H1-H3 verdicts under Brief rev. 4 (see results/PREREG.md, Amendment A1). usage: hyp.py  -> results/hypotheses.csv, results/hypotheses_detail.json
Claim selection is on z only (vote-unit z >= 2); censored claims (no verified reversal within kmax = N/3) and trivial claims (k < 5) are
counted beside every statistic, never dropped silently. kappa_m = k/(z sqrt(N_eff,m)), N_eff,m = 4/SE_model^2 (H2 statistic);
kappa_s uses the sandwich N_eff; kappa_s = rho * kappa_m, rho = SE_sandwich/SE_model. tau_N = k/(z sqrt(N)) normalises by total N."""
import json, sys
import numpy as np, pandas as pd
import analysis_load as L

FAMS = ["remove", "flip_pooled"]
NORMS = {"N": "N", "n_ij": "n_ij", "n_touch": "n_touch", "N_eff_model": "Neff_model", "N_eff_sandwich": "Neff_vote"}
B = 1000
rng = np.random.default_rng(20261204)


def select(d):
    d = d[(d.unit == "vote") & (d.z_vote >= 2) & d.family.isin(FAMS)].copy()
    d["censored"] = d.k_best.isna()
    d["trivial"] = d.k_best < 5
    return d


def lk(d, norm):
    n = d[NORMS[norm]].clip(lower=1)
    return np.log(d.k_best / (d.z_vote * np.sqrt(n)))


def _stats(y, lz, g, des, ng, nd):
    """y: log kappa, lz: log z, g: dataset code (0..ng-1), des: design code of each claim (0..nd-1)."""
    n = np.bincount(g, minlength=ng).astype(float); ok = n > 0
    my = np.bincount(g, y, ng) / np.maximum(n, 1); mx = np.bincount(g, lz, ng) / np.maximum(n, 1)
    xm, ym = lz - mx[g], y - my[g]
    beta = float((xm * ym).sum() / (xm ** 2).sum())
    res = y - beta * (lz - lz.mean())
    a = np.bincount(g, res, ng) / np.maximum(n, 1)
    s2e = float(((res - a[g]) ** 2).sum() / max(len(y) - ok.sum(), 1))
    s2a = max(0.0, float(np.var(a[ok], ddof=1) - np.mean(s2e / n[ok]))) if ok.sum() > 1 else np.nan
    nn = np.bincount(des, minlength=nd); dm = (np.bincount(des, res, nd) / np.maximum(nn, 1))[nn > 0]
    return dict(beta=beta, sd_dataset=float(np.sqrt(s2a)), sd_design=float(dm.std(ddof=1)), ratio_design=float(np.exp(dm.max() - dm.min())),
                s_e=float(np.sqrt(s2e)), design_means=dm)


def h2_stats(df, ycol):
    """between-dataset SD of the random intercept (moment estimator, bias-corrected) and between-design SD of adjusted design means."""
    df = df.dropna(subset=[ycol])
    g = pd.factorize(df.ds_id)[0]; des, dnames = pd.factorize(df.design)
    st = _stats(df[ycol].values, np.log(df.z_vote.values), g, des, g.max() + 1, len(dnames))
    st["design_means"] = dict(zip(sorted(dnames) if False else [dnames[k] for k in np.unique(des)], st["design_means"]))
    return st


def h2_boot(df, ycol, nb=B):
    """dataset-level bootstrap: resample datasets within design (NBA seasons), then claims within each drawn dataset."""
    df = df.dropna(subset=[ycol])
    y, lz = df[ycol].values, np.log(df.z_vote.values)
    idx = {k: v.values for k, v in df.groupby("ds_id").indices.items()} if False else {k: np.asarray(v) for k, v in df.reset_index(drop=True).groupby("ds_id").indices.items()}
    dsdes = df.reset_index(drop=True).groupby("ds_id").design.first()
    desc = pd.factorize(dsdes)[0]; by = {c: [k for k, v in zip(dsdes.index, desc) if v == c] for c in np.unique(desc)}
    dcode = dict(zip(dsdes.index, desc))
    out = {"sd_dataset": [], "sd_design": [], "ratio_design": []}
    for _ in range(nb):
        ii, gg, dd, t = [], [], [], 0
        for c, ids in by.items():
            for s in rng.choice(ids, len(ids)):
                ix = idx[s]; pick = ix[rng.integers(0, len(ix), len(ix))]
                ii.append(pick); gg.append(np.full(len(pick), t)); dd.append(np.full(len(pick), c)); t += 1
        ii, gg, dd = np.concatenate(ii), np.concatenate(gg), np.concatenate(dd)
        st = _stats(y[ii], lz[ii], gg, dd, t, len(by))
        for k in out: out[k].append(st[k])
    return {k: np.nanpercentile(v, [2.5, 97.5]).tolist() for k, v in out.items()}


def verdict(lo, hi, thr=2.0):
    return "supported" if hi <= thr else "refuted" if lo > thr else "inconclusive"


def h3(d):
    """k_best / k_lin within [1/1.5, 1.5] below the threshold on k/N_eff,m estimated on the pilot (MT-Bench human + NBA 2015); k_lin undefined = outside."""
    out, rows = {}, []
    d = d[~d.censored].copy()
    d["ratio"] = d.k_best / d.k_lin
    d["ok"] = ((d.ratio >= 1 / 1.5) & (d.ratio <= 1.5)).astype(float)       # NaN ratio (k_lin undefined) -> False
    d["kN"] = d.k_best / d.Neff_model
    pil = d.dataset.isin(["mtbench_human", "nba_2015"])
    for fam in FAMS:
        p = d[pil & (d.family == fam)].sort_values("kN")
        star = 0.0
        for r in np.unique(p.kN.values):
            if p.ok[p.kN <= r].mean() >= 0.9: star = r
        oos = d[~pil & (d.family == fam)]
        for tname, thr in (("pilot", star), ("fixed 0.1", 0.1), ("fixed 0.2", 0.2)):
            below = oos[oos.kN <= thr]
            if len(below) == 0: continue
            # dataset-level bootstrap of the out-of-sample fraction
            ids = below.dataset.unique(); byds = {k: v.ok.values for k, v in below.groupby("dataset")}
            bs = []
            for _ in range(B):
                parts = [byds[s][rng.integers(0, len(byds[s]), len(byds[s]))] for s in rng.choice(ids, len(ids))]
                bs.append(np.concatenate(parts).mean())
            lo, hi = np.percentile(bs, [2.5, 97.5])
            v = "supported" if lo >= 0.9 else "refuted" if hi < 0.9 else "inconclusive"
            nds = len(ids)
            if nds < 3: v += f" (interval resamples claims of only {nds} dataset(s): claim-level, not dataset-level)"
            if tname == "pilot":
                out[fam] = dict(k_over_Neff_star=float(star), n_pilot=int(len(p)), n_oos_below=int(len(below)), n_oos=int(len(oos)),
                                frac_ok_oos_below=float(below.ok.mean()), ci=[float(lo), float(hi)], undefined_k_lin_share_oos=float(oos.k_lin.isna().mean()),
                                by_design={g: dict(n=int(len(y)), frac_ok=float(y.ok.mean()), median_ratio=float(np.nanmedian(y.ratio)), frac_lin_undefined=float(y.k_lin.isna().mean()))
                                           for g, y in below.groupby("design")},
                                above_star_by_design={g: dict(n=int(len(y)), frac_ok=float(y.ok.mean()), median_ratio=float(np.nanmedian(y.ratio))) for g, y in oos[oos.kN > star].groupby("design")})
            comp = ", ".join(f"{g} {len(y)}" for g, y in below.groupby("design"))
            rows.append(dict(H="H3", family=fam, statistic=f"share of out-of-sample claims with k/N_eff,m <= {thr:.3f} ({tname} threshold) whose k_exact/k_lin is in [1/1.5,1.5]",
                             value=float(below.ok.mean()), lo=float(lo), hi=float(hi), verdict=v, threshold_stated_before_run="share >= 0.90 (PREREG v1; N_eff sandwich)",
                             threshold_changed_after_seeing=(tname == "pilot"), n_claims=int(len(below)), n_datasets=int(nds), share_of_claims_covered=float(len(below) / len(oos)),
                             interval_unit="dataset-level bootstrap" if nds >= 3 else "claim-level (fewer than 3 datasets)",
                             caveat=((f"{int((p.kN <= star).sum())} of {len(p)} pilot claims are at or below the threshold; " if tname == "pilot" else "")
                                     + f"{len(below)} of {len(oos)} out-of-sample claims ({len(below) / len(oos):.0%}) are below it, from {comp}; fraction as a function of the threshold: results/h3_threshold.csv"),
                             reason=("variable k/N_eff switched from sandwich to model-based N_eff (Brief rev. 4) after Arena/GPT-4/NBA had been run; the pilot threshold was re-estimated on the pilot only"
                                     if tname == "pilot" else "fixed small threshold requested by story-repo (experiment-repo#9); not fitted on any data")))
    return out, rows


def main():
    d = select(L.load())
    d["ds_id"] = d.dataset
    detail, rows = {}, []
    cens = d.groupby(["design", "family"]).agg(n=("k_best", "size"), censored=("censored", "mean"), trivial=("trivial", "mean")).round(3)
    detail["selection_z>=2"] = {f"{a}|{b}": v for (a, b), v in cens.to_dict("index").items()}
    for fam in FAMS:
        x = d[(d.family == fam) & ~d.censored].copy()
        detail.setdefault("H2", {})[fam] = {}
        for nm in NORMS:
            x["y"] = lk(x, nm)
            st = h2_stats(x, "y"); bo = h2_boot(x, "y")
            st["boot95_exp_sd_dataset"] = np.exp(bo["sd_dataset"]).tolist(); st["boot95_exp_sd_design"] = np.exp(bo["sd_design"]).tolist()
            st["boot95_ratio_design"] = bo["ratio_design"]
            st["exp_sd_dataset"] = float(np.exp(st["sd_dataset"])); st["exp_sd_design"] = float(np.exp(st["sd_design"]))
            detail["H2"][fam][nm] = st
            if nm == "N_eff_model":
                lo, hi = st["boot95_exp_sd_dataset"]
                rows.append(dict(H="H2", family=fam, statistic=f"exp(SD of dataset intercept a_d), kappa_m=k/(z sqrt(N_eff,m)), datasets=Arena,MT human,MT GPT-4,{x.ds_id.nunique() - 3} NBA seasons with >= 1 tested claim",
                                 value=st["exp_sd_dataset"], lo=lo, hi=hi, verdict=verdict(lo, hi), n_datasets=int(x.ds_id.nunique()),
                                 interval_unit="dataset-level bootstrap (67 datasets, 64 of them NBA seasons: a within-sport statement)"))
                lo, hi = st["boot95_exp_sd_design"]
                rows.append(dict(H="H2", family=fam, statistic="exp(SD of 4 design means of log kappa_m, NBA pooled)", value=st["exp_sd_design"], lo=lo, hi=hi,
                                 verdict="inconclusive (design level not identified: one dataset each for crowd, expert, LLM judge; rule applied to the claim-level interval would give '" + verdict(lo, hi) + "')",
                                 interval_unit="claim-level for crowd/expert/judge (n = 1 dataset each), season-level for sport: does not bound the between-design spread; resolution in h2_power.csv"))
                lo, hi = st["boot95_ratio_design"]
                rows.append(dict(H="H2", family=fam, statistic="max/min design mean kappa_m (descriptive; PREREG v1 statistic)", value=st["ratio_design"], lo=lo, hi=hi,
                                 verdict="descriptive (design level not identified; see the SD of design means row)",
                                 interval_unit="claim-level for crowd/expert/judge (n = 1 dataset each), season-level for sport"))
    detail["H3"], r3 = h3(d); rows += r3
    json.dump(detail, open("/hutian/repo/results/hypotheses_detail.json", "w"), indent=1, default=str)
    out = pd.DataFrame(rows)
    t2 = "upper bound of exp(SD) <= 2 supported; lower bound > 2 refuted (Brief rev. 4; PREREG v1: ratio of design medians > 2)"
    if "threshold_stated_before_run" not in out: out["threshold_stated_before_run"] = np.nan
    if "reason" not in out: out["reason"] = ""
    h2 = out.H == "H2"
    out.loc[h2, "threshold_stated_before_run"] = t2
    out.loc[h2, "threshold_changed_after_seeing"] = True
    out.loc[h2, "reason"] = "statistic and N_eff definition changed from PREREG v1 to Brief rev. 4 (variance component, model-based N_eff) on request of idea-repo/story-repo after the Arena, MT-Bench and NBA tables existed; v1 median-ratio kept as descriptive row"
    out.to_csv("/hutian/repo/results/hypotheses.csv", index=False)
    print(out.drop(columns=["statistic"]).round(3).to_string())
    for fam in FAMS:
        for nm, st in detail["H2"][fam].items():
            print(fam, nm, "exp sd_ds %.2f %s  exp sd_des %.2f %s ratio %.2f" % (st["exp_sd_dataset"], np.round(st["boot95_exp_sd_dataset"], 2), st["exp_sd_design"], np.round(st["boot95_exp_sd_design"], 2), st["ratio_design"]))
    print(cens)


if __name__ == "__main__":
    main()
