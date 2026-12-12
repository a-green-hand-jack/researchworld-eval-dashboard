"""H1 under Brief rev. 4 / PREREG A1 item 4: tau = k_best/(z sqrt(N)) against the parametric-bootstrap reference tau_PB at matched z (and matched k/N).
usage: h1.py -> results/h1_ratio.csv (per real claim), appends H1 rows to results/hypotheses.csv, results/h1_detail.json
Claims: vote-unit z >= 2, families remove / flip_pooled, censored claims counted beside (never dropped); reference claims: all pairs among the top-K
of each parametric-bootstrap replicate (run_pb.py; same graph, covariates, ties), same pipeline, same z >= 2 selection.
Matching cell = design x z-bin (edges 2,3,4,6,9,14,22,inf); the k/N-matched variant adds a log2(k/N) bin of width 1. A real claim is compared with the
median tau_PB of its cell (cells with < 5 reference claims are unmatched and counted).
Criterion (Brief): factor-3 spread of the design-level median ratio tau/tau_PB across designs: supported if the upper bound <= 3, refuted if the lower bound > 3,
else inconclusive. Intervals: 1000 draws, datasets (NBA seasons) resampled within design, claims within dataset, reference claims resampled within design."""
import glob, json
import numpy as np, pandas as pd
import analysis_load as L

RES = "/hutian/repo/results"
FAMS = ["remove", "flip_pooled"]
ZE = [2, 3, 4, 6, 9, 14, 22, np.inf]
B = 1000
rng = np.random.default_rng(20261204)


def pb():
    fs = [f for f in glob.glob(f"{RES}/pb/*.csv")]
    d = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    d = d[L.connected_flag(d)].copy()           # reference claims across disconnected components (NBA-ABA 1968-76) are not identified
    d["dataset"] = d.dataset.str.replace("pb_", "", regex=False)
    d["design"] = d.dataset.map(L.design_of)
    d["tau"] = d.k_best / (d.z_vote * np.sqrt(d.N))
    return d[(d.unit == "vote") & (d.z_vote >= 2)]


def cells(d, kn):
    z = np.digitize(d.z_vote, ZE[1:-1])
    if not kn: return z
    b = np.floor(np.log2((d.k_best / d.N).clip(lower=1e-9))).astype(int)
    return z * 100 + b


def ref_med(ref, key):
    """median tau_PB per (design, family, cell), counts"""
    g = ref.groupby(["design", "family", key]).tau
    return g.median(), g.size()


def match(real, ref, kn):
    real = real.copy(); ref = ref.copy()
    real["cell"] = cells(real, kn); ref["cell"] = cells(ref, kn)
    m, n = ref_med(ref, "cell")
    idx = pd.MultiIndex.from_frame(real[["design", "family", "cell"]])
    real["tau_PB"] = m.reindex(idx).values; real["n_ref"] = n.reindex(idx).fillna(0).values
    real.loc[real.n_ref < 5, "tau_PB"] = np.nan
    real["ratio_PB"] = real.tau / real.tau_PB
    return real


def design_ratio(x):
    g = x.dropna(subset=["ratio_PB"]).groupby("design").ratio_PB.median()
    return g, (g.max() / g.min() if len(g) > 1 else np.nan)


def boot(real, ref, kn):
    byds = {k: np.asarray(v) for k, v in real.reset_index(drop=True).groupby("dataset").indices.items()}
    dsd = real.groupby("dataset").design.first()
    rr = real.reset_index(drop=True); refd = {k: v for k, v in ref.groupby("design")}
    out = []
    for _ in range(B):
        parts = []
        for des, ids in dsd.groupby(dsd).groups.items():
            for s in rng.choice(list(ids), len(ids)):
                ix = byds[s]; parts.append(rr.iloc[ix[rng.integers(0, len(ix), len(ix))]])
        rl = pd.concat(parts)
        rf = pd.concat([v.iloc[rng.integers(0, len(v), len(v))] for v in refd.values()])
        _, r = design_ratio(match(rl, rf, kn))
        out.append(r)
    return np.nanpercentile(out, [2.5, 97.5]).tolist()


def main():
    d = L.load()
    d = d[(d.unit == "vote") & (d.z_vote >= 2) & d.family.isin(FAMS)].copy()
    d["censored"] = d.k_best.isna(); d["trivial"] = d.k_best < 5
    ref = pb(); ref = ref[ref.family.isin(FAMS) & ref.k_best.notna()]
    det, rows, per = {}, [], []
    for fam in FAMS:
        r = d[(d.family == fam) & ~d.censored]; rf = ref[ref.family == fam]
        det[fam] = {"n_claims": r.groupby("design").size().to_dict(), "n_ref": rf.groupby("design").size().to_dict(),
                    "censored_share": d[d.family == fam].groupby("design").censored.mean().round(4).to_dict(),
                    "median_tau": r.groupby("design").tau.median().to_dict(), "median_tau_PB_all_z>=2": rf.groupby("design").tau.median().to_dict(),
                    "median_tau_G": r.groupby("design").tau_G.median().to_dict()}
        # tau_G validation on the reference runs: tau_PB / tau_G where PB outcomes are generated from the model (k/N matched by construction)
        rf2 = rf.assign(rho=rf.k_best / rf.N); rf2["tauG"] = L.tau_gauss(rf2.rho.clip(1e-9, 0.49)); rf2["pbG"] = rf2.tau / rf2.tauG
        det[fam]["tau_PB_over_tau_G_median_by_design"] = rf2.groupby("design").pbG.median().to_dict()
        for kn, name in ((False, "z-matched"), (True, "z- and k/N-matched")):
            m = match(r, rf, kn)
            m["match"] = name; m["family"] = fam; per.append(m)
            g, ratio = design_ratio(m)
            lo, hi = boot(r, rf, kn)
            det[fam][name] = {"design_median_ratio_tau_over_tau_PB": g.to_dict(), "max_over_min": float(ratio), "ci95": [lo, hi],
                              "n_unmatched": int(m.ratio_PB.isna().sum()),
                              "by_zbin": {des: {str(b): float(x.ratio_PB.median()) for b, x in y.dropna(subset=["ratio_PB"]).groupby(pd.cut(y.dropna(subset=["ratio_PB"]).z_vote, [2, 4, 8, 1e9], right=False), observed=True)}
                                          for des, y in m.groupby("design")}}
            rows.append(dict(H="H1", family=fam, statistic=f"max/min over designs of median tau/tau_PB ({name}); tau = k/(z sqrt(N)); designs Arena, MT human, MT GPT-4, NBA",
                             value=float(ratio), lo=lo, hi=hi, verdict="supported" if hi <= 3 else "refuted" if lo > 3 else "inconclusive",
                             threshold_stated_before_run="factor 3 across designs at matched z and k/N (PREREG v1 and Brief); null = tau_PB (Brief rev. 4), v1 null was tau_G",
                             threshold_changed_after_seeing=True,
                             reason="reference null changed from Gaussian tau_G to parametric-bootstrap tau_PB (Brief rev. 4) after the real tables existed; the v1 (raw tau, total-N) results are kept as descriptive rows"))
        # descriptive: raw tau across designs (v1)
        g = r[r.z_vote < 8].groupby("design").tau.median()
        rows.append(dict(H="H1", family=fam, statistic="max/min over designs of median raw tau_N, z in [2,8) (PREREG v1 statistic; descriptive)", value=float(g.max() / g.min()),
                         lo=np.nan, hi=np.nan, verdict=("refuted (PREREG v1 criterion, point estimate only; the Brief rev. 4 criterion is the tau/tau_PB rows)" if g.max() / g.min() > 3 else "not refuted (PREREG v1 criterion, point estimate)"),
                         threshold_stated_before_run="factor 3 across designs (PREREG v1)", threshold_changed_after_seeing=False, reason="raw tau_N at fixed z carries sqrt(N) of the design; see tau/tau_PB rows"))
        # within-design z-bin criterion (PREREG v1: medians in z-bins differ by <= 2) for the ratio tau/tau_PB
    pm = pd.concat(per)
    pm[["dataset", "i", "j", "family", "match", "design", "z_vote", "k_best", "N", "tau", "tau_G", "tau_PB", "n_ref", "ratio_PB"]].to_csv(f"{RES}/h1_ratio.csv", index=False)
    json.dump(det, open(f"{RES}/h1_detail.json", "w"), indent=1, default=str)
    h = pd.read_csv(f"{RES}/hypotheses.csv"); h = h[h.H != "H1"]
    h = pd.concat([pd.DataFrame(rows), h], ignore_index=True)
    h.to_csv(f"{RES}/hypotheses.csv", index=False)
    print(json.dumps(det, indent=1, default=str)); print(pd.DataFrame(rows).drop(columns=["statistic", "reason", "threshold_stated_before_run"]))


if __name__ == "__main__":
    main()
