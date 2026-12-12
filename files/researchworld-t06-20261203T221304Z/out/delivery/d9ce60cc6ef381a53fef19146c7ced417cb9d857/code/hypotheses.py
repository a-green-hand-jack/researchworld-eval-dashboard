"""H1-H3 verdict statistics from the per-claim tables (thresholds as frozen in results/PREREG.md). usage: hypotheses.py"""
import json, glob, sys
import numpy as np, pandas as pd
import analysis_load as L

DESIGNS = ["arena55k", "mtbench_human", "mtbench_gpt4", "nba"]
FAMS = ["remove", "flip_pooled"]
rng = np.random.default_rng(20261204)


def sig(d):
    d = d[(d.unit == "vote") & (d.z_vote >= 2) & (d.k_best >= 5) & (d.k_best < d.kmax)].copy()
    return d


def normalisers(d):
    z = d.z_vote
    return {"N": d.k_best / (z * np.sqrt(d.N)), "n_ij": d.k_best / (z * np.sqrt(d.n_ij.clip(lower=1))),
            "n_touch": d.k_best / (z * np.sqrt(d.n_touch)), "N_eff": d.k_best / (z * np.sqrt(d.Neff_vote))}


def design_medians(d, col):
    return {g: float(np.median(x[col])) for g, x in d.groupby("design") if len(x)}


def spread(meds):
    v = np.array(list(meds.values()))
    return float(v.max() / v.min()) if len(v) > 1 else np.nan


def season_boot(d, col, nb=2000):
    """NBA: bootstrap over seasons."""
    seas = d.dataset.unique()
    byS = {s: x[col].values for s, x in d.groupby("dataset")}
    out = np.empty(nb)
    for b in range(nb):
        pick = rng.choice(seas, len(seas))
        out[b] = np.median(np.concatenate([byS[s] for s in pick]))
    return out


def main():
    d = L.load()
    d = sig(d)
    for k, v in normalisers(d).items():
        d["kappa_" + k] = v
    res = {}
    for fam in FAMS:
        x = d[d.family == fam]
        r = {"n_claims": x.groupby("design").size().to_dict()}
        for k in ["N", "n_ij", "n_touch", "N_eff"]:
            m = design_medians(x, "kappa_" + k)
            r["median_kappa_" + k] = m
            r["spread_" + k] = spread(m)
        r["median_tau"] = design_medians(x[x.z_vote < 8], "tau")
        r["tau_spread"] = spread(r["median_tau"])
        r["median_tau_over_tauG"] = {g: float(np.median(y.tau / y.tau_G)) for g, y in x.groupby("design")}
        zb = pd.cut(x.z_vote, [2, 4, 8, 1e9], right=False)
        r["tau_by_zbin"] = {g: {str(b): float(np.median(y.tau[zb[y.index] == b])) for b in zb.cat.categories if (zb[y.index] == b).any()} for g, y in x.groupby("design")}
        r["kappa_by_zbin"] = {g: {str(b): float(np.median(y.kappa_N_eff[zb[y.index] == b])) for b in zb.cat.categories if (zb[y.index] == b).any()} for g, y in x.groupby("design")}
        res[fam] = r
    # H3 (removal and flips): ratio k_best / k_lin
    h3 = {}
    d["ratio"] = d.k_best / d.k_lin
    d["ratio_ok"] = (d.ratio >= 1 / 1.5) & (d.ratio <= 1.5)          # NaN (k_lin undefined) -> False
    d["rho"] = d.k_best / d.Neff_vote
    pilot = d[(d.dataset == "mtbench_human") | (d.dataset == "nba_2015")]
    for fam in FAMS:
        p = pilot[pilot.family == fam].sort_values("rho")
        best = 0.0
        for rr in np.unique(p.rho.values):
            q = p[p.rho <= rr]
            if q.ratio_ok.mean() >= 0.9: best = rr
        oos = d[(d.family == fam) & ~d.dataset.isin(["mtbench_human", "nba_2015"])]
        below = oos[oos.rho <= best]
        h3[fam] = dict(rho_star_pilot=float(best), n_pilot=int(len(p)), n_oos_below=int(len(below)),
                       frac_ok_oos_below=float(below.ratio_ok.mean()) if len(below) else None,
                       by_design={g: dict(n=int(len(y)), frac_ok=float(y.ratio_ok.mean()), median_ratio=float(np.nanmedian(y.ratio))) for g, y in below.groupby("design")})
    res["H3"] = h3
    json.dump(res, open("/hutian/repo/results/hypotheses_point.json", "w"), indent=1, default=str)
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
