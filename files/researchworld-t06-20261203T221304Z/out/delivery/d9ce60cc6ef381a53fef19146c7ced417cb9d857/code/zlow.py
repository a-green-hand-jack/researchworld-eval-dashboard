"""Sensitivity of H1-H3 to the z range: the same statistics as hyp.py / h1.py on claims with vote-unit z in [1, 2) (the fragile claims; the main tests use z >= 2).
usage: zlow.py -> results/hypotheses_zlow.csv.  Only Arena and NBA have claims in [1, 2) (MT-Bench: none), so 'across designs' means two designs; k < 5 (trivial) and censored claims
(no verified reversal within kmax = N/3) are counted beside every row and the statistics use uncensored claims, as in the main run. H3 thresholds are the main run's pilot thresholds
(0.218 removal, 0.887 flips; fitted on z >= 2 pilot claims) and the fixed 0.1 / 0.2 / 0.3 / 0.5; out-of-sample = not MT-Bench human / NBA 2015."""
import json
import numpy as np, pandas as pd
import analysis_load as L, hyp, h1

LO, HI = 1.0, 2.0
h1.ZE = [LO, 1.25, 1.5, HI, np.inf]
PIL = ["mtbench_human", "nba_2015"]
rng = np.random.default_rng(20261204)
STAR = {f: json.load(open("/hutian/repo/results/hypotheses_detail.json"))["H3"][f]["k_over_Neff_star"] for f in hyp.FAMS}   # pilot thresholds of the main run (needs hyp.py first)


def pb_low():
    import glob
    fs = glob.glob(f"{h1.RES}/pb/*.csv")
    d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    d = d[L.connected_flag(d)].copy()
    d["dataset"] = d.dataset.str.replace("pb_", "", regex=False); d["design"] = d.dataset.map(L.design_of)
    d["tau"] = d.k_best / (d.z_vote * np.sqrt(d.N))
    return d[(d.unit == "vote") & (d.z_vote >= LO) & (d.z_vote < HI)]


def main():
    d0 = L.load()
    d = d0[(d0.unit == "vote") & (d0.z_vote >= LO) & (d0.z_vote < HI) & d0.family.isin(hyp.FAMS)].copy()
    d["censored"] = d.k_best.isna(); d["trivial"] = d.k_best < 5
    d["ds_id"] = d.dataset
    rows = []
    zr = "z in [1,2)"
    cnt = d.groupby(["design", "family"]).agg(n=("k_best", "size"), censored_share=("censored", "mean"), trivial_k_lt5_share=("trivial", "mean"), n_datasets=("dataset", "nunique")).round(3)
    print(cnt)
    ref = pb_low(); ref = ref[ref.family.isin(hyp.FAMS) & ref.k_best.notna()]
    for fam in hyp.FAMS:
        c = cnt.xs(fam, level="family"); note = "; ".join(f"{g}: n={int(r.n)}, censored {r.censored_share:.0%}, k<5 {r.trivial_k_lt5_share:.0%}" for g, r in c.iterrows())
        x = d[(d.family == fam) & ~d.censored].copy()
        # H1
        r = x; rf = ref[ref.family == fam]
        for kn, name in ((False, "z-matched"), (True, "z- and k/N-matched")):
            m = h1.match(r, rf, kn); g, ratio = h1.design_ratio(m); lo, hi = h1.boot(r, rf, kn)
            rows.append(dict(H="H1", z_range=zr, family=fam, statistic=f"max/min over designs of median tau/tau_PB ({name}); designs with claims in the range: {', '.join(g.index)}; per-design medians " + ", ".join(f"{a} {b:.2f}" for a, b in g.items()),
                             value=float(ratio), lo=lo, hi=hi, verdict=hyp.verdict(lo, hi, 3.0), selection=note, n_claims=int(len(r)), n_unmatched=int(m.ratio_PB.isna().sum()),
                             interval_unit="dataset-level (NBA seasons) / claim-level (Arena, one dataset)"))
        # H2
        x["y"] = hyp.lk(x, "N_eff_model"); st = hyp.h2_stats(x, "y"); bo = hyp.h2_boot(x, "y")
        lo, hi = np.exp(bo["sd_dataset"])
        rows.append(dict(H="H2", z_range=zr, family=fam, statistic=f"exp(SD of dataset intercept a_d), kappa_m; {x.ds_id.nunique()} datasets (Arena + NBA seasons with claims in the range)", value=float(np.exp(st["sd_dataset"])), lo=lo, hi=hi,
                         verdict=hyp.verdict(lo, hi), selection=note, n_claims=int(len(x)), interval_unit="dataset-level bootstrap"))
        lo, hi = bo["ratio_design"]
        rows.append(dict(H="H2", z_range=zr, family=fam, statistic="max/min of the two design means of kappa_m (Arena, NBA); descriptive", value=st["ratio_design"], lo=lo, hi=hi,
                         verdict="descriptive (two designs; Arena is one dataset: claim-level interval)", selection=note, n_claims=int(len(x)), interval_unit="claim-level for Arena, season-level for NBA"))
        # H3
        x["ratio"] = x.k_best / x.k_lin
        x["ok"] = ((x.ratio >= 1 / 1.5) & (x.ratio <= 1.5)).astype(float); x["kN"] = x.k_best / x.Neff_model
        oos = x[~x.dataset.isin(PIL)]
        for tname, thr in (("fixed 0.1", .1), ("fixed 0.2", .2), ("fixed 0.3", .3), ("fixed 0.5", .5), ("main pilot", STAR[fam]), ("none (all uncensored)", np.inf)):
            b = oos[oos.kN <= thr]
            if len(b) == 0: continue
            ids = b.dataset.unique(); by = {k: v.ok.values for k, v in b.groupby("dataset")}
            bs = [np.concatenate([by[s][rng.integers(0, len(by[s]), len(by[s]))] for s in rng.choice(ids, len(ids))]).mean() for _ in range(1000)]
            lo, hi = np.percentile(bs, [2.5, 97.5])
            rows.append(dict(H="H3", z_range=zr, family=fam, statistic=f"share of out-of-sample claims with k/N_eff,m <= {thr:.3g} ({tname}) with k_best/k_lin in [1/1.5,1.5]", value=float(b.ok.mean()), lo=lo, hi=hi,
                             verdict="supported" if lo >= .9 else "refuted" if hi < .9 else "inconclusive", selection=note, n_claims=int(len(b)), n_datasets=int(len(ids)), share_of_claims_covered=float(len(b) / len(oos)),
                             interval_unit="dataset-level bootstrap" if len(ids) >= 3 else "claim-level (fewer than 3 datasets)",
                             median_ratio_k_best_over_k_lin=float(np.nanmedian(b.ratio)), frac_k_lin_undefined=float(b.k_lin.isna().mean())))
    out = pd.DataFrame(rows); out.to_csv("/hutian/repo/results/hypotheses_zlow.csv", index=False)
    print(out.drop(columns=["statistic", "selection"]).round(3).to_string())


if __name__ == "__main__":
    main()
