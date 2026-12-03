"""Assemble the tidy result tables from the raw experiment outputs and fit the pre-specified scaling model.

Reads results/e*.csv (raw outputs of the experiment scripts), writes results/tables/*.csv:
  conclusions, attacks, noise, validity_exact, validity_amip, fits, datasets, summary, leverage, ablation
No number is computed here that is not a deterministic function of those raw files (and of the data
files for the datasets table).  usage: analyze.py [--results DIR]
"""
import argparse, glob, hashlib, os, sys, json, zlib
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--results", default=os.path.join(HERE, "..", "..", "results"))
ap.add_argument("--data", default=os.environ.get("BT_DATA", "/hutian/data"))
args = ap.parse_args()
R = args.results; T = os.path.join(R, "tables"); os.makedirs(T, exist_ok=True)
NAMES = {"arena55k": "arena", "mtbench_human": "mth", "mtbench_gpt4": "mtg"}
ELO_NAT = np.log(10) / 400
BUD = ["delete", "flip"]
ZBANDS = [0, 2, 4, 8, np.inf]
ZLAB = ["<2", "2-4", "4-8", ">=8"]


_to_csv = pd.DataFrame.to_csv           # tables are written with 6 significant digits (keeps them small)
pd.DataFrame.to_csv = lambda self, *a, **k: _to_csv(self, *a, **{"float_format": "%.6g", **k})


def ds_of(name): return "nba" if str(name).startswith("nba") else NAMES.get(name, name)
def key(d, a, b, s): return f"{d}|{s}|{'~'.join(sorted([a, b]))}"
def read(pattern):
    fs = sorted(glob.glob(os.path.join(R, pattern)))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


# ------------------------------------------------------------------ E1: conclusions and attacks
e1 = read("e1_*.csv")
if len(e1):
    e1["ds"] = e1.dataset.map(ds_of)
    e1["slice"] = e1["slice"].astype(str)
    e1["conclusion_id"] = [f"{d}|{s}|{t}|pair_order|{a}>{b}" for d, s, t, a, b in zip(e1.ds, e1.slice, e1.tie, e1.a, e1.b)]
    e1["pkey"] = [key(d, a, b, s) for d, a, b, s in zip(e1.ds, e1.a, e1.b, e1.slice)]
    for bud in BUD:
        e1[f"censored_{bud}"] = ~np.isfinite(e1[f"k_{bud}"])
        e1[f"share_{bud}"] = e1[f"k_{bud}"] / e1.N
    e1["zband"] = pd.cut(e1.z, ZBANDS, labels=ZLAB, right=False)
    e1["sigma_nat"] = e1.se_elo * ELO_NAT; e1["delta_nat"] = e1.delta_elo * ELO_NAT

e1_all = e1.copy()          # includes the tie-dropped fits (ablation); every H2/summary below uses tie == "half" only
# ------------------------------------------------------------------ top-1 / top-k from the pair rows
extra = []
for (ds, sl, tie), g in e1_all.groupby(["ds", "slice", "tie"]):
    items = sorted(set(g.a) | set(g.b))
    # rank by number of items beaten with the point estimate (pair rows oriented a>b): wins = how many b's
    wins = {i: 0 for i in items}
    for a in g.a: wins[a] += 1
    order = sorted(items, key=lambda i: -wins[i])
    if len(order) < 6 or any(wins[order[i]] != len(order) - 1 - i for i in range(len(order))):
        continue     # needs a complete pair list (all pairs, no exactly tied pair) to define the ranking
    for kind, kk in [("top1", 1), ("topk3", 3), ("topk5", 5)]:
        top, rest = set(order[:kk]), set(order[kk:])
        cross = g[g.a.isin(top) & g.b.isin(rest)]
        if not len(cross): continue
        row = dict(ds=ds, slice=sl, tie=tie, type=kind, N=cross.N.iloc[0], items=len(items))
        j = cross.k_delete.idxmin()
        r = cross.loc[j]
        row.update(a=r.a, b=r.b, z=r.z, z_min_cross=cross.z.min(), n_eff=r.n_eff, pass_cluster=bool(cross.pass_cluster.all()),
                   pass_plain=bool(cross.pass_plain.all()), n_cross_pairs=len(cross))
        for bud in BUD:
            row[f"k_{bud}"] = cross[f"k_{bud}"].min()
            row[f"share_{bud}"] = row[f"k_{bud}"] / row["N"]
        row["conclusion_id"] = f"{ds}|{sl}|{tie}|{kind}"
        extra.append(row)
e1x = pd.DataFrame(extra)

# conclusions table
cc = []
for _, r in e1_all.iterrows():
    cc.append(dict(dataset=r.ds, slice=r.slice, tie_handling=r.tie, conclusion_id=r.conclusion_id, type="pair_order",
                   item_a=r.a, item_b=r.b, N=r.N, n_pair_direct=r.direct, no_direct_votes=bool(r.direct == 0), delta_hat_elo=r.delta_elo,
                   sigma_delta_elo=r.se_elo, z=r.z, n_eff=r.n_eff, passes_ci=r.pass_cluster, passes_ci_plain=r.pass_plain,
                   ci_lo_elo=r.ci_lo_cluster, ci_hi_elo=r.ci_hi_cluster, tie_rate=r.tie_rate,
                   bootstrap_unit={"arena": "prompt", "mth": "question", "mtg": "question", "nba": "game date"}[r.ds]))
for _, r in e1x.iterrows():
    cc.append(dict(dataset=r.ds, slice=r.slice, tie_handling=r.tie, conclusion_id=r.conclusion_id, type=r.type,
                   item_a=r.a, item_b=r.b, N=r.N, z=r.z, n_eff=r.n_eff, passes_ci=r.pass_cluster,
                   passes_ci_plain=r.pass_plain, n_pair_direct=np.nan, z_min_cross=r.z_min_cross))
pd.DataFrame(cc).to_csv(os.path.join(T, "conclusions.csv"), index=False)

e1 = e1_all[e1_all.tie == "half"].copy()
# E2 replicates: interval for k per conclusion
e2 = read("e2_*.csv")
if len(e2):
    e2["ds"] = e2.dataset.map(ds_of); e2["slice"] = e2["slice"].astype(str)
    e2["pkey"] = [key(d, a, b, s) for d, a, b, s in zip(e2.ds, e2.a, e2.b, e2.slice)]
    e2["N_"] = e2.N

# attacks table (long)
STRATS = ["g1", "g01", "n1", "swap", "fw"]
rows = []
boot_q = {}
if len(e2):
    for bud in BUD:
        if f"k_{bud}" not in e2: continue
        q = e2[np.isfinite(e2[f"k_{bud}"])].groupby("pkey")[f"k_{bud}"].quantile([0.025, 0.975]).unstack()
        cnt = e2.groupby("pkey").size()
        for pk in q.index: boot_q[(pk, bud)] = (q.loc[pk, 0.025], q.loc[pk, 0.975], cnt[pk])
unit = {"arena": "prompt", "mth": "question", "mtg": "question", "nba": "game date"}
for _, r in e1_all.iterrows():
    for bud in BUD:
        lo, hi, nb = boot_q.get((r.pkey, bud), (np.nan, np.nan, np.nan))
        k = r[f"k_{bud}"]
        rows.append(dict(conclusion_id=r.conclusion_id, dataset=r.ds, budget_type=bud, strategy="best", k_found=k,
                         censored=bool(not np.isfinite(k)), refit_verified=True, search_slack=r[f"slack_{bud}"],
                         k_greedy=r[f"kgreedy_{bud}"], k_boot_lo=lo, k_boot_hi=hi, B=nb, resampled_unit=unit[r.ds]))
        for st in STRATS:
            c = f"k_{bud}_{st}"
            if c in r and pd.notna(r[c]):
                rows.append(dict(conclusion_id=r.conclusion_id, dataset=r.ds, budget_type=bud, strategy=st,
                                 k_found=r[c], censored=bool(not np.isfinite(r[c])), refit_verified=True))
        rows.append(dict(conclusion_id=r.conclusion_id, dataset=r.ds, budget_type=bud, strategy="amip_first_order_estimate",
                         k_found=r[f"amip_{bud}"], censored=bool(not np.isfinite(r[f"amip_{bud}"])), refit_verified=False))
for _, r in e1x.iterrows():
    for bud in BUD:
        rows.append(dict(conclusion_id=r.conclusion_id, dataset=r.ds, budget_type=bud, strategy="min_over_pair_conclusions",
                         k_found=r[f"k_{bud}"], censored=bool(not np.isfinite(r[f"k_{bud}"])), refit_verified=True))
# E4 ablation budgets
e4 = read("e4_*.csv")
ABL = {"flip_tie": "flip_tie", "inject": "inject", "delete_pair": "delete_two_items", "flip_pair": "flip_two_items",
       "drop_delete": "delete_ties_dropped", "drop_flip": "flip_ties_dropped",
       "top20_delete": "delete_top20_items", "top20_flip": "flip_top20_items"}
if len(e4):
    e4["ds"] = e4.dataset.map(ds_of); e4["slice"] = e4["slice"].astype(str)
    for _, r in e4.iterrows():
        cid = f"{r.ds}|{r.slice}|half|pair_order|{r.a}>{r.b}"
        for c, nm in ABL.items():
            if c in r and pd.notna(r[c]):
                rows.append(dict(conclusion_id=cid + ("|tie_dropped_fit" if "drop" in c else ""), dataset=r.ds,
                                 budget_type=nm, strategy="best(g1,g01,swap)", k_found=r[c],
                                 censored=bool(not np.isfinite(r[c])), refit_verified=True))
pd.DataFrame(rows).to_csv(os.path.join(T, "attacks.csv"), index=False)

# ------------------------------------------------------------------ E3: noise and amplification
e3files = [f for f in sorted(glob.glob(os.path.join(R, "e3_*.csv"))) if not f.endswith("_grid.csv")]
e3 = pd.concat([pd.read_csv(f) for f in e3files], ignore_index=True) if e3files else pd.DataFrame()
if len(e3):
    e3["ds"] = e3.dataset.map(ds_of); e3["slice"] = e3["slice"].astype(str)
    e3["pkey"] = [key(d, a, b, s) for d, a, b, s in zip(e3.ds, e3.a, e3.b, e3.slice)]
    for kind in ["delete", "flip", "cluster"]:
        e3[f"flag_extrap_{kind}"] = e3[f"knoise_fit_{kind}"] > e3.N
    e3["design_effect"] = e3.s2_cluster / e3.s2_delete
    noise_rows = []
    cid_of = dict(zip([key(d, a, b, sl) for d, a, b, sl in zip(e1.ds, e1.a, e1.b, e1.slice)],
                      e1.conclusion_id))
    for _, r in e3.iterrows():
        for kind, nm in [("delete", "random_delete"), ("flip", "random_flip"), ("cluster", "random_cluster_delete")]:
            noise_rows.append(dict(conclusion_id=cid_of.get(r.pkey, f"{r.ds}|{r.slice}|half|pair_order|{r.a}>{r.b}"), dataset=r.ds,
                                   perturbation=nm, k_noise_matched_magnitude=r[f"knoise_fit_{kind}"],
                                   k_noise_fixed_gamma_half=r[f"knoise_{kind}"], law_gamma=r[f"gamma_{kind}"],
                                   law_s2_per_vote=r[f"s2_{kind}"], extrapolated_beyond_N=bool(r[f"flag_extrap_{kind}"]),
                                   design_effect_cluster_over_vote=r.design_effect, z=r.z, n_eff=r.n_eff, N=r.N))
    pd.DataFrame(noise_rows).to_csv(os.path.join(T, "noise.csv"), index=False)
    e3grid = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(R, "e3_*_grid.csv")))], ignore_index=True)
    e3grid.groupby(["dataset", "kind", "frac"], as_index=False).agg(
        pflip_mean=("pflip", "mean"), rms_median=("rms", "median"), mean_shift_median=("mean_shift", "median"),
        n_rows=("rms", "size")).to_csv(os.path.join(T, "noise_grid_summary.csv"), index=False)
    m = e1.merge(e3[["pkey", "knoise_fit_delete", "knoise_fit_flip", "knoise_fit_cluster", "knoise_delete", "knoise_flip",
                     "gamma_delete", "gamma_flip", "design_effect"]], on="pkey", how="left")
    for bud in BUD:
        m[f"ampl_{bud}"] = m[f"knoise_fit_{bud}"] / m[f"k_{bud}"]
    m["ampl_cluster_vs_delete"] = m.knoise_fit_cluster / m.k_delete
    e1 = m

# ------------------------------------------------------------------ H2: scaling model
def design(df, dsl, bud, centre):
    y = np.log(df[f"k_{bud}"].values)
    X = [np.ones(len(df)) * 0]
    cols = [(df.ds == d).values.astype(float) for d in dsl]
    X = np.column_stack(cols + [np.log(df.z.values) - centre[0], np.log(df.n_eff.values) - centre[1]])
    return X, y


def ols(df, dsl, bud, centre):
    X, y = design(df, dsl, bud, centre)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    return beta, res


def passing_proxy(e1d):
    """per-dataset z threshold used to define 'passing' in the replicate fits (E2 has no nested bootstrap)"""
    zc = {}
    for d, g in e1d.groupby("ds"):
        npass = g[~g.pass_cluster].z
        zc[d] = max(1.96, float(npass.quantile(0.95))) if len(npass) else 1.96
    return zc


fit_rows = []
DSL = ["arena", "mth", "mtg", "nba"]
if len(e1):
    DSL = [d for d in DSL if d in set(e1.ds)]
    zc = passing_proxy(e1)
    direct_of = dict(zip(e1.pkey, e1.direct))

    def rep_fit(e2s, dsl, bud, centre):
        """OLS refit per E2 replicate on the passing-proxy rows `e2s`; list of coefficient vectors"""
        out = []
        for _, g in e2s.groupby("rep"):
            if set(dsl) <= set(g.ds) and len(g) > len(dsl) + 3:
                out.append(ols(g, dsl, bud, centre)[0])
        return out

    def rep_ci(est, vals):
        if len(vals) < 10: return np.nan, np.nan, np.nan, 0
        se = float(np.std(vals, ddof=1)); return est - 1.96 * se, est + 1.96 * se, se, len(vals)

    lodo_rows = []
    for bud in BUD:
        e2p_all = pd.DataFrame()
        if len(e2) and f"k_{bud}" in e2:
            e2p_all = e2[np.isfinite(e2[f"k_{bud}"]) & (e2.z > 0)]
            e2p_all = e2p_all[[z >= zc.get(d, 1.96) for z, d in zip(e2p_all.z, e2p_all.ds)]].copy()
            e2p_all["direct_full"] = [direct_of.get(key(d, a, b, s), np.nan) for d, a, b, s in
                                      zip(e2p_all.ds, e2p_all.a, e2p_all.b, e2p_all.slice.astype(str))]
        base = e1[e1.pass_cluster & np.isfinite(e1[f"k_{bud}"]) & (e1.z > 0)]
        n_cens = int((e1.pass_cluster & ~np.isfinite(e1[f"k_{bud}"])).sum())
        centre = (np.log(base.z).mean(), np.log(base.n_eff).mean())
        beta, res = ols(base, DSL, bud, centre)
        # replicate fits from E2 (data bootstrap of the whole pipeline)
        reps = []
        if len(e2) and f"k_{bud}" in e2:
            e2p = e2[np.isfinite(e2[f"k_{bud}"]) & (e2.z > 0)]
            e2p = e2p[[z >= zc.get(d, 1.96) for z, d in zip(e2p.z, e2p.ds)]]
            for r_, g in e2p.groupby("rep"):
                if set(DSL) <= set(g.ds) and len(g) > len(DSL) + 3:
                    b_, _ = ols(g, DSL, bud, centre); reps.append(b_)
        reps = np.array(reps)
        nrep = len(reps)
        def ci(idx_fn):
            est = idx_fn(beta)
            if nrep < 10: return est, np.nan, np.nan, np.nan
            v = np.array([idx_fn(b_) for b_ in reps]); se = v.std(ddof=1)
            return est, est - 1.96 * se, est + 1.96 * se, se
        nds = len(DSL)
        spec = f"log k_{bud} ~ dataset FE + b log z + d log n_eff (passing conclusions, centred covariates)"
        for nm, fn in [("b_log_z", lambda b: b[nds]), ("d_log_neff", lambda b: b[nds + 1])]:
            est, lo, hi, se = ci(fn)
            fit_rows.append(dict(spec=spec, budget=bud, term=nm, estimate=est, ci_lo=lo, ci_hi=hi, se_boot=se,
                                 method="E1 point fit; CI = est +- 1.96 sd of refits over E2 data-bootstrap replicates",
                                 n_rows=len(base), n_censored_passing=n_cens, n_replicates=nrep,
                                 predicted={"b_log_z": 1.0, "d_log_neff": 0.5}[nm]))
        for i, d in enumerate(DSL):
            est, lo, hi, se = ci(lambda b, i=i: b[i])
            fit_rows.append(dict(spec=spec, budget=bud, term=f"intercept_{d}", estimate=est, ci_lo=lo, ci_hi=hi,
                                 se_boot=se, method="as above", n_rows=int((base.ds == d).sum()), n_replicates=nrep))
        gaps = []
        for i in range(nds):
            for j in range(i + 1, nds):
                est, lo, hi, se = ci(lambda b, i=i, j=j: b[i] - b[j])
                gaps.append((abs(est), DSL[i], DSL[j]))
                fit_rows.append(dict(spec=spec, budget=bud, term=f"intercept_gap_{DSL[i]}-{DSL[j]}", estimate=est,
                                     ci_lo=lo, ci_hi=hi, se_boot=se, method="as above", n_replicates=nrep,
                                     predicted=0.0, note="H2a: all |gap| CI inside +-log 2 = %.3f" % np.log(2)))
        # H2a verdict on the largest gap
        gmax = max(gaps)
        fit_rows.append(dict(spec=spec, budget=bud, term="largest_abs_intercept_gap", estimate=gmax[0],
                             note=f"between {gmax[1]} and {gmax[2]}; log 2 = {np.log(2):.3f}", n_replicates=nrep))
        fit_rows.append(dict(spec=spec, budget=bud, term="residual_sd_log_k", estimate=float(res.std(ddof=len(beta))),
                             n_rows=len(base)))
        # fixed-theory constant: a_ds = median k/(z sqrt(n_eff)); first-principles a from the AMIP estimate
        for d in DSL:
            g = base[base.ds == d]
            a_fit = g[f"k_{bud}"] / (g.z * np.sqrt(g.n_eff))
            a_amip = g[f"amip_{bud}"] / (g.z * np.sqrt(g.n_eff))
            a_amip = a_amip[np.isfinite(a_amip)]
            # replicate medians of the same ratio (E2 passing proxy)
            ci_lo = ci_hi = np.nan
            if len(e2) and f"k_{bud}" in e2:
                e2d = e2[(e2.ds == d) & np.isfinite(e2[f"k_{bud}"]) & (e2.z >= zc.get(d, 1.96))]
                meds = e2d.groupby("rep").apply(lambda h: np.median(h[f"k_{bud}"] / (h.z * np.sqrt(h.n_eff))))
                if len(meds) >= 10:
                    sd_ = float(meds.std(ddof=1)); ci_lo, ci_hi = float(np.median(a_fit)) - 1.96 * sd_, float(np.median(a_fit)) + 1.96 * sd_
            fit_rows.append(dict(spec="a = k_found / (z sqrt(n_eff)), median over passing conclusions", budget=bud,
                                 term=f"a_fitted_{d}", estimate=float(np.median(a_fit)), ci_lo=ci_lo, ci_hi=ci_hi,
                                 method="CI: estimate +- 1.96 sd of per-replicate medians (E2)", n_rows=len(g)))
            fit_rows.append(dict(spec="a = amip_k / (z sqrt(n_eff)), median over passing conclusions", budget=bud,
                                 term=f"a_firstorder_{d}", estimate=float(np.median(a_amip)) if len(a_amip) else np.nan,
                                 n_rows=len(a_amip), method="first-order estimate, no refit"))
        # leave-one-dataset-out
        for hold in DSL:
            tr = base[base.ds != hold]; te = base[base.ds == hold]
            if len(te) == 0 or tr.ds.nunique() < 1: continue
            dl = [d for d in DSL if d != hold]
            b_, _ = ols(tr, dl, bud, centre)
            # held-out prediction with the mean intercept of the training datasets (the collapse hypothesis)
            alpha = np.mean(b_[: len(dl)])
            pred = alpha + b_[len(dl)] * (np.log(te.z) - centre[0]) + b_[len(dl) + 1] * (np.log(te.n_eff) - centre[1])
            ratio = np.exp(np.log(te[f"k_{bud}"].values) - pred.values)
            # theory-fixed variant: b=1, d=1/2, intercept = median log-ratio of training sets
            lr = np.log(tr[f"k_{bud}"] / (tr.z * np.sqrt(tr.n_eff))); a0 = np.median(lr)
            pred2 = a0 + np.log(te.z * np.sqrt(te.n_eff))
            ratio2 = np.exp(np.log(te[f"k_{bud}"].values) - pred2.values)
            # null predictors scored by the same rule on the same held-out conclusions: constant fitted on the
            # training datasets as the median log ratio (as in the fixed-exponent variant)
            kt, ktr = te[f"k_{bud}"].values, tr[f"k_{bud}"]
            preds = {"law (b=1, d=1/2)": pred2.values,
                     "null k = c z": np.median(np.log(ktr / tr.z)) + np.log(te.z.values),
                     "null k/N = c": np.median(np.log(ktr / tr.N)) + np.log(te.N.values),
                     "null k = c": np.full(len(te), np.median(np.log(ktr)))}
            for pn, pv in preds.items():
                lr_ = np.log(kt) - pv
                lodo_rows.append(dict(budget=bud, heldout=hold, predictor=pn, n_heldout=len(te),
                                      hit_within_factor2=float(np.mean(np.abs(lr_) < np.log(2))),
                                      median_abs_log2_ratio=float(np.median(np.abs(lr_)) / np.log(2)),
                                      median_ratio_actual_over_pred=float(np.exp(np.median(lr_)))))
            for nm, rt in [("fitted exponents", ratio), ("fixed b=1,d=1/2", ratio2)]:
                fit_rows.append(dict(spec=f"LODO ({nm})", budget=bud, term=f"heldout_{hold}",
                                     estimate=float(np.mean((rt > 0.5) & (rt < 2))),
                                     n_rows=len(te), note="fraction of held-out passing conclusions with actual/predicted k within [1/2,2]; "
                                                          f"median ratio {np.median(rt):.3f}"))
        # variants: slopes per dataset, all conclusions with z>=1, season FE
        for d in DSL:
            g = base[base.ds == d]
            if len(g) < 8: continue
            X = np.column_stack([np.ones(len(g)), np.log(g.z) - centre[0], np.log(g.n_eff) - centre[1]])
            b_, *_ = np.linalg.lstsq(X, np.log(g[f"k_{bud}"].values), rcond=None)
            rv = rep_fit(e2p_all[e2p_all.ds == d], [d], bud, centre) if len(e2) else []
            for j_, (nm, v) in enumerate([("b_log_z", b_[1]), ("d_log_neff", b_[2])]):
                lo_, hi_, se_, nr_ = rep_ci(v, [r_[j_ + 1] for r_ in rv])
                fit_rows.append(dict(spec=f"per-dataset fit ({d})", budget=bud, term=nm, estimate=v, n_rows=len(g),
                                     ci_lo=lo_, ci_hi=hi_, se_boot=se_, n_replicates=nr_,
                                     method="CI: estimate +- 1.96 sd over E2 replicate refits" if nr_ else "point estimate only"))
        nd = base[base.direct > 0]
        b_, _ = ols(nd, DSL, bud, centre)
        rv = rep_fit(e2p_all[e2p_all.direct_full > 0], DSL, bud, centre) if len(e2) else []
        for nm, v in [("b_log_z", b_[nds]), ("d_log_neff", b_[nds + 1])]:
            lo_, hi_, se_, nr_ = rep_ci(v, [r_[nds + (nm == "d_log_neff")] for r_ in rv])
            fit_rows.append(dict(spec="variant: passing conclusions whose pair has >=1 direct vote", budget=bud, term=nm,
                                 estimate=v, n_rows=len(nd), ci_lo=lo_, ci_hi=hi_, se_boot=se_, n_replicates=nr_,
                                 method="CI: estimate +- 1.96 sd over E2 replicate refits" if nr_ else "point estimate"))
        # same variant: dataset intercepts and their largest gap (post hoc, like the variant itself)
        def maxgap(b): ic = np.asarray(b[:nds]); return float(ic.max() - ic.min())
        gv = [maxgap(r_) for r_ in rv if len(r_) == nds + 2]
        lo_, hi_, se_, nr_ = rep_ci(maxgap(b_), gv)
        fit_rows.append(dict(spec="variant: passing conclusions whose pair has >=1 direct vote", budget=bud,
                             term="largest_abs_intercept_gap", estimate=maxgap(b_), ci_lo=lo_, ci_hi=hi_, se_boot=se_,
                             n_replicates=nr_, n_rows=len(nd), predicted=0.0,
                             note="max - min of the dataset intercepts; log 2 = %.3f" % np.log(2)))
        for i, d in enumerate(DSL):
            fit_rows.append(dict(spec="variant: passing conclusions whose pair has >=1 direct vote", budget=bud,
                                 term=f"intercept_{d}", estimate=b_[i], n_rows=int((nd.ds == d).sum()), method="point estimate"))
        allz = e1[np.isfinite(e1[f"k_{bud}"]) & (e1.z >= 1)]
        b_, _ = ols(allz, DSL, bud, centre)
        fit_rows.append(dict(spec="variant: all conclusions with z>=1 (passing or not)", budget=bud, term="b_log_z",
                             estimate=b_[nds], n_rows=len(allz), method="point estimate"))
        fit_rows.append(dict(spec="variant: all conclusions with z>=1 (passing or not)", budget=bud, term="d_log_neff",
                             estimate=b_[nds + 1], n_rows=len(allz), method="point estimate"))
pd.DataFrame(fit_rows).to_csv(os.path.join(T, "fits.csv"), index=False)
if len(e1): pd.DataFrame(lodo_rows).to_csv(os.path.join(T, "lodo_nulls.csv"), index=False)


# ------------------------------------------------------------------ resampling intervals for the summary
def wmedian(x, w):
    o = np.argsort(x); x, w = x[o], w[o]; c = np.cumsum(w)
    return float(x[np.searchsorted(c, 0.5 * c[-1])]) if c[-1] > 0 else np.nan


def summary_boot(ds, allg, g, bud, B=1000, seed=7):
    """95% percentile interval over *units of the design*: NBA resamples seasons; Arena and MT-Bench resample items
    (a pair's weight is the product of its two items' multiplicities). Conditional on the passing set (the CI test
    is not redone inside)."""
    rng = np.random.default_rng(seed + zlib.crc32(f"{ds}{bud}".encode()) % 10_000)
    if ds == "nba":
        units = sorted(allg.slice.unique()); idx = {u: i for i, u in enumerate(units)}
        ug = np.array([idx[u] for u in g.slice]); ua = np.array([idx[u] for u in allg.slice])
    else:
        items = sorted(set(allg.a) | set(allg.b)); idx = {u: i for i, u in enumerate(items)}
        ga, gb = np.array([idx[u] for u in g.a]), np.array([idx[u] for u in g.b])
        aa, ab = np.array([idx[u] for u in allg.a]), np.array([idx[u] for u in allg.b])
    share = g[f"share_{bud}"].values; k = g[f"k_{bud}"].values
    am = g[f"ampl_{bud}"].values if f"ampl_{bud}" in g else None
    out = {key_: [] for key_ in ["k_median", "share_median", "frac_share_lt_1pct", "frac_ampl_gt2", "frac_passing"]}
    n_u = len(units) if ds == "nba" else len(items)
    for _ in range(B):
        m = np.bincount(rng.integers(0, n_u, n_u), minlength=n_u).astype(float)
        w, wall = (m[ug], m[ua]) if ds == "nba" else (m[ga] * m[gb], m[aa] * m[ab])
        ok = np.isfinite(k) & (w > 0)
        if ok.sum() == 0 or wall.sum() == 0: continue
        out["k_median"].append(wmedian(k[ok], w[ok])); out["share_median"].append(wmedian(share[ok], w[ok]))
        out["frac_share_lt_1pct"].append(float((w * (share < 0.01)).sum() / w.sum()))
        if am is not None:
            fa = np.isfinite(am) & (w > 0)
            if fa.sum(): out["frac_ampl_gt2"].append(float((w[fa] * (am[fa] > 2)).sum() / w[fa].sum()))
        out["frac_passing"].append(float(w.sum() / wall.sum()))
    res = {}
    for key_, v in out.items():
        if len(v) > 20: res[f"{key_}_lo"], res[f"{key_}_hi"] = np.percentile(v, [2.5, 97.5])
    return res

# ------------------------------------------------------------------ summary (Table 2a / C1 / C4 / C3)
sm = []
if len(e1):
    for (ds, bud), _ in [((d, b), 0) for d in DSL for b in BUD]:
        g = e1[(e1.ds == ds) & e1.pass_cluster & (e1.z > 0)]
        if not len(g): continue
        share = g[f"share_{bud}"]; k = g[f"k_{bud}"]
        am = g.get(f"ampl_{bud}", pd.Series(dtype=float))
        row = dict(dataset=ds, budget=bud, n_conclusions=int((e1.ds == ds).sum()), n_passing=len(g),
                   n_passing_censored=int((~np.isfinite(k)).sum()),
                   k_median=k.median(), k_q10=k.quantile(.1), k_q90=k.quantile(.9),
                   share_median=share.median(), share_q10=share.quantile(.1), share_q90=share.quantile(.9),
                   frac_share_lt_0p1pct=float((share < 0.001).mean()), frac_share_lt_1pct=float((share < 0.01).mean()),
                   slack_median=g[f"slack_{bud}"].median(), slack_max=g[f"slack_{bud}"].max(),
                   refine_gain_median=((g[f"kgreedy_{bud}"] - k) / g[f"kgreedy_{bud}"]).median(),
                   refine_gain_max=((g[f"kgreedy_{bud}"] - k) / g[f"kgreedy_{bud}"]).max(),
                   k_over_z_sqrt_neff_median=(k / (g.z * np.sqrt(g.n_eff))).median())
        if len(am.dropna()):
            ok = g[f"knoise_fit_{bud}"].notna() & np.isfinite(am)   # amplification exists only where E3 was run
            row.update(ampl_median=am.median(), ampl_q10=am.quantile(.1), ampl_q90=am.quantile(.9),
                       n_with_noise_reference=int(ok.sum()),
                       frac_ampl_gt2=float((am[ok] > 2).mean()), frac_ampl_gt10=float((am[ok] > 10).mean()),
                       frac_noise_beyond_N=float((g[f"knoise_fit_{bud}"][ok] > g.N[ok]).mean()))
        row["C1_median_share_below_1pct"] = bool(row["share_median"] < 0.01)
        row.update(summary_boot(ds, e1[e1.ds == ds], g, bud))
        row["frac_passing"] = len(g) / int((e1.ds == ds).sum())
        gd = g[g.direct > 0]
        row.update(n_passing_no_direct_votes=len(g) - len(gd), share_median_direct_only=gd[f"share_{bud}"].median(),
                   k_median_direct_only=gd[f"k_{bud}"].median(), frac_share_lt_1pct_direct_only=float((gd[f"share_{bud}"] < 0.01).mean()))
        row["interval_unit"] = "seasons" if ds == "nba" else "items"
        sm.append(row)
    # by z band
    def zband_ampl(gp, bud):
        """Amplification among passing conclusions that have a noise reference (E3 run) in the band."""
        c = f"ampl_{bud}"
        if not len(gp) or c not in gp or f"knoise_fit_{bud}" not in gp:
            return dict(n_passing_with_noise_ref=0, frac_passing_ampl_gt2=np.nan, frac_passing_ampl_gt10=np.nan)
        am = gp[c][gp[f"knoise_fit_{bud}"].notna() & np.isfinite(gp[c])]
        return dict(n_passing_with_noise_ref=len(am), frac_passing_ampl_gt2=float((am > 2).mean()) if len(am) else np.nan,
                    frac_passing_ampl_gt10=float((am > 10).mean()) if len(am) else np.nan)
    zb = []
    for ds in DSL:
        for bud in BUD:
            for band, g in e1[(e1.ds == ds) & (e1.z > 0)].groupby("zband", observed=True):
                gp = g[g.pass_cluster]
                zb.append(dict(dataset=ds, budget=bud, z_band=band, n=len(g), n_passing=len(gp),
                               share_median_all=g[f"share_{bud}"].median(),
                               share_median_passing=gp[f"share_{bud}"].median() if len(gp) else np.nan,
                               frac_passing_share_lt_0p1pct=float((gp[f"share_{bud}"] < 0.001).mean()) if len(gp) else np.nan,
                               frac_passing_share_lt_1pct=float((gp[f"share_{bud}"] < 0.01).mean()) if len(gp) else np.nan,
                               ampl_median_passing=gp[f"ampl_{bud}"].median() if (len(gp) and f"ampl_{bud}" in gp) else np.nan,
                               **zband_ampl(gp, bud),
                               frac_pass_cluster=float(g.pass_cluster.mean()), frac_pass_plain=float(g.pass_plain.mean())))
    pd.DataFrame(zb).to_csv(os.path.join(T, "summary_by_zband.csv"), index=False)
    # top-1 / top-k
    if len(e1x):
        e1x.drop(columns=[]).to_csv(os.path.join(T, "summary_top1_topk.csv"), index=False)
pd.DataFrame(sm).to_csv(os.path.join(T, "summary.csv"), index=False)

# design-effect sweep for the amplification (Arena has no user id): ampl(DE) = ampl * DE^(-1/(2 gamma)) (noise rms x sqrt(DE) reaches Delta at k_noise / DE^(1/(2 gamma)))
if len(e1) and "ampl_delete" in e1:
    sw = []
    for ds in DSL:
        g = e1[(e1.ds == ds) & e1.pass_cluster & (e1.z > 0) & np.isfinite(e1.ampl_delete)]
        if not len(g): continue
        for de in [1, 2, 4, 8, 16]:
            for bud in BUD:
                if f"ampl_{bud}" not in g: continue
                gam = g[f"gamma_{bud}"].clip(0.3, 1.0)
                a2 = g[f"ampl_{bud}"] * de ** (-1 / (2 * gam))
                sw.append(dict(dataset=ds, budget=bud, design_effect=de, ampl_median=a2.median(),
                               frac_ampl_gt2=float((a2 > 2).mean()), frac_ampl_gt10=float((a2 > 10).mean())))
        sw.append(dict(dataset=ds, budget="delete", design_effect=np.nan, note="measured cluster/vote variance ratio (E3), median",
                       ampl_median=float(g.design_effect.median())))
    pd.DataFrame(sw).to_csv(os.path.join(T, "design_effect_sweep.csv"), index=False)

# ------------------------------------------------------------------ validity: E0 exact, E0b slack, E6 amip
e0 = read("e0_*.csv")
if len(e0):
    e0["instance_id"] = e0.source + "|" + e0.inst.astype(str) + "|" + e0.pair.astype(str)
    e0["synthetic"] = e0.source == "synthetic"
    e0["gap_found_vs_exact"] = (e0.k_found - e0.k_exact)
    e0.to_csv(os.path.join(T, "validity_exact.csv"), index=False)
    ok = e0[~e0.exact_censored]
    s0 = ok.groupby(["source", "budget"]).apply(lambda g: pd.Series(dict(
        n=len(g), frac_exact=float((g.k_found == g.k_exact).mean()), max_gap=float((g.k_found - g.k_exact).max()),
        mean_rel_gap=float(((g.k_found - g.k_exact) / g.k_exact).mean()),
        frac_exact_g1=float((g.k_g1 == g.k_exact).mean()), frac_exact_g01=float((g.k_g01 == g.k_exact).mean()),
        frac_exact_n1=float((g.k_n1 == g.k_exact).mean()), frac_exact_swap=float((g.k_swap == g.k_exact).mean()),
        frac_exact_fw=float((g.k_fw == g.k_exact).mean()),
        n_censored=int(e0[(e0.source == g.name[0]) & (e0.budget == g.name[1]) & e0.exact_censored].shape[0])))).reset_index()
    s0.to_csv(os.path.join(T, "validity_exact_summary.csv"), index=False)
e0b = read("e0b_*.csv")
if len(e0b):
    e0b["ds"] = e0b.dataset.map(ds_of)
    rows = []
    for bud in BUD:
        gr = e0b[[f"k_{bud}_g1", f"k_{bud}_g01", f"k_{bud}_g03", f"k_{bud}_n1"]].min(axis=1)
        e0b[f"refine_gain_{bud}"] = (gr - e0b[f"k_{bud}"]) / gr
        for st in ["g1", "g01", "g03", "n1", "swap", "fw"]:
            e0b[f"rel_{bud}_{st}"] = e0b[f"k_{bud}_{st}"] / e0b[f"k_{bud}"] - 1
    e0b.to_csv(os.path.join(T, "validity_search_slack.csv"), index=False)

e6 = read("e6_*.csv")
if len(e6):
    e6["ds"] = e6.dataset.map(ds_of)
    e6["size_ratio_refit_over_pred"] = e6.refit_shift / e6.pred_shift
    e6["sparse"] = e6.min_item_votes < e6.min_item_votes.quantile(0.1)
    e6.to_csv(os.path.join(T, "validity_amip.csv"), index=False)
    out = []
    from scipy.stats import spearmanr
    for (ds, f), g in e6.groupby(["ds", "frac"]):
        g = g[g.pred_shift < 0]
        if len(g) < 5: continue
        out.append(dict(dataset=ds, frac_of_N=f, n=len(g), spearman_pred_vs_refit=spearmanr(g.pred_shift, g.refit_shift)[0],
                        median_ratio_refit_over_pred=g.size_ratio_refit_over_pred.median(),
                        q10=g.size_ratio_refit_over_pred.quantile(.1), q90=g.size_ratio_refit_over_pred.quantile(.9),
                        frac_flipped_refit=float(g.flipped_refit.mean()), frac_flip_predicted=float(g.flipped_pred.mean()),
                        frac_flip_agree=float((g.flipped_refit == g.flipped_pred).mean())))
    pd.DataFrame(out).to_csv(os.path.join(T, "validity_amip_summary.csv"), index=False)
# k_amip vs k_found (E1)
if len(e1):
    va = []
    from scipy.stats import spearmanr
    for ds in DSL:
        for bud in BUD:
            g = e1[(e1.ds == ds) & (e1.z > 0) & np.isfinite(e1[f"amip_{bud}"]) & np.isfinite(e1[f"k_{bud}"])]
            if len(g) < 5: continue
            lr = np.log(g[f"amip_{bud}"] / g[f"k_{bud}"])
            va.append(dict(dataset=ds, budget=bud, n=len(g), spearman_amip_vs_kfound=spearmanr(g[f"amip_{bud}"], g[f"k_{bud}"])[0],
                           median_ratio_amip_over_k=float(np.exp(lr.median())), q10=float(np.exp(lr.quantile(.1))),
                           q90=float(np.exp(lr.quantile(.9))), frac_amip_within_factor2=float((lr.abs() < np.log(2)).mean()),
                           frac_amip_inf=float((~np.isfinite(e1[(e1.ds == ds)][f"amip_{bud}"])).mean())))
    pd.DataFrame(va).to_csv(os.path.join(T, "validity_amip_vs_kfound.csv"), index=False)

# ------------------------------------------------------------------ leverage quantiles
lev = read("leverage_*.csv")
if len(lev):
    lev["ds"] = lev.dataset.map(ds_of)
    q = lev.groupby("ds")[["g_max", "g_top1pct", "g_p50", "g_p90"]].describe(percentiles=[.1, .5, .9]).stack(level=0)
    q.to_csv(os.path.join(T, "leverage_summary.csv"))
    lev.to_csv(os.path.join(T, "leverage.csv"), index=False)

# ------------------------------------------------------------------ E4 ablation summary
if len(e4):
    ab = []
    for ds, g in e4.groupby("ds"):
        gp = g[g.z >= 2]
        for c in ["flip_tie", "inject", "delete_pair", "flip_pair", "drop_delete", "drop_flip", "top20_delete", "top20_flip"]:
            if c not in gp: continue
            ref = gp.base_flip if c in ("base_flip", "flip_tie", "flip_pair", "drop_flip", "top20_flip") else gp.base_delete
            ratio = gp[c] / ref
            ab.append(dict(dataset=ds, variant=c, n=len(gp), median_ratio_to_base=ratio.median(),
                           q10=ratio.quantile(.1), q90=ratio.quantile(.9),
                           reference="base_flip" if c in ("base_flip", "flip_tie", "flip_pair", "drop_flip", "top20_flip") else "base_delete"))
    pd.DataFrame(ab).to_csv(os.path.join(T, "ablation_summary.csv"), index=False)

# ------------------------------------------------------------------ E5 matched pair
e5f = os.path.join(R, "e5_matched.csv")
if os.path.exists(e5f):
    e5 = pd.read_csv(e5f)
    pivot = {}
    out = []
    for bud in BUD:
        pt = e5[(e5.rep == 0)]
        hu = pt[pt.judge == "human_matched"].set_index("pair"); gp = pt[pt.judge == "gpt4_matched"].set_index("pair")
        # pairs align by model pair, orientation may differ: match on unordered names
        hu["pk"] = ["~".join(sorted([a, b])) for a, b in zip(hu.a, hu.b)]; gp["pk"] = ["~".join(sorted([a, b])) for a, b in zip(gp.a, gp.b)]
        mm = hu.reset_index().merge(gp.reset_index(), on="pk", suffixes=("_h", "_g"))
        mm["same_order"] = mm.a_h == mm.a_g
        mm["ratio_k"] = mm[f"k_{bud}_h"] / mm[f"k_{bud}_g"]
        mm["ratio_z"] = mm.z_h / mm.z_g; mm["ratio_neff"] = mm.n_eff_h / mm.n_eff_g
        mm["budget"] = bud
        # bootstrap over questions (replicates 1..B): paired log-ratio per replicate, pooled across pairs by median
        reps = e5[e5.rep > 0].copy(); reps["pk"] = ["~".join(sorted([a, b])) for a, b in zip(reps.a, reps.b)]
        hh = reps[reps.judge == "human_matched"].set_index(["rep", "pk"]); gg = reps[reps.judge == "gpt4_matched"].set_index(["rep", "pk"])
        lr = np.log(hh[f"k_{bud}"] / gg[f"k_{bud}"]).replace([np.inf, -np.inf], np.nan).dropna()
        pooled = lr.groupby("rep").median()                       # pooled (median over the 15 pairs) per replicate
        per_pair = lr.groupby("pk").agg(lo=lambda x: x.quantile(.025), hi=lambda x: x.quantile(.975))
        mm = mm.merge(per_pair, left_on="pk", right_index=True, how="left")
        mm["ratio_k_ci_lo"] = np.exp(mm["lo"]); mm["ratio_k_ci_hi"] = np.exp(mm["hi"]); mm = mm.drop(columns=["lo", "hi"])
        out.append(mm)
        zz = pd.DataFrame(dict(budget=bud, pooled_ratio_median_over_pairs=float(np.exp(np.median(np.log(mm.ratio_k)))),
                               pooled_ci_lo=float(np.exp(pooled.quantile(.025))), pooled_ci_hi=float(np.exp(pooled.quantile(.975))),
                               B=int(pooled.size), inside_factor2=bool(np.exp(pooled.quantile(.025)) > .5 and np.exp(pooled.quantile(.975)) < 2)), index=[0])
        pivot[bud] = zz
    pd.concat(out).to_csv(os.path.join(T, "e5_pairs.csv"), index=False)
    pd.concat(pivot.values()).to_csv(os.path.join(T, "e5_pooled.csv"), index=False)

# ------------------------------------------------------------------ direct votes of the pair against k_found
if len(e1):
    dv = []
    for ds in DSL:
        for bud in BUD:
            g = e1[(e1.ds == ds) & e1.pass_cluster & np.isfinite(e1[f"k_{bud}"]) & (e1.z > 0)]   # the passing set of the fits
            if not len(g): continue
            k = g[f"k_{bud}"]; nd = g.direct; a_ = k / (g.z * np.sqrt(g.n_eff)); big = k > nd
            ai = (g[f"amip_{bud}"] / (g.z * np.sqrt(g.n_eff))).where(np.isfinite(g[f"amip_{bud}"]))
            row = dict(dataset=ds, budget=bud, n_passing=len(g), median_n_pair_direct=float(nd.median()), median_k_found=float(k.median()),
                       share_no_direct_votes=float((nd == 0).mean()), share_k_gt_n_pair_direct=float(big.mean()),
                       median_k_over_n_pair_direct_where_direct=float((k / nd)[nd > 0].median()))
            for nm, msk in [("k_gt_direct", big), ("k_le_direct", ~big), ("direct_gt0_k_gt_direct", big & (nd > 0))]:
                row.update({f"n_{nm}": int(msk.sum()), f"a_fitted_median_{nm}": float(a_[msk].median()) if msk.any() else np.nan,
                            f"a_firstorder_median_{nm}": float(ai[msk].median()) if ai[msk].notna().any() else np.nan})
            dv.append(row)
    pd.DataFrame(dv).to_csv(os.path.join(T, "direct_votes_vs_k.csv"), index=False)

# ------------------------------------------------------------------ datasets
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""): h.update(ch)
    return h.hexdigest()


files = {"arena": "arena55k.csv", "mth": "mt_human.parquet", "mtg": "mt_gpt4.parquet", "nba": "nbaallelo.csv"}
meta = {
    "arena": dict(name="Chatbot Arena human preference 55k", design="crowd votes (pairwise, ties, no user id)", licence="apache-2.0",
                  version="HF lmarena-ai/arena-human-preference-55k commit 18c298340948c0e7f7727399fd459cca6ce0ca6f", cluster="prompt text"),
    "mth": dict(name="MT-Bench human judgments", design="expert votes (80 questions x 2 turns, 6 models)", licence="cc-by-4.0",
                version="HF lmsys/mt_bench_human_judgments commit f7d2896d2cc5d80f8b55c2bbc722613555233c25", cluster="question_id"),
    "mtg": dict(name="MT-Bench GPT-4 pair judgments", design="LLM judge (same cells as human set)", licence="cc-by-4.0",
                version="HF lmsys/mt_bench_human_judgments commit f7d2896d2cc5d80f8b55c2bbc722613555233c25", cluster="question_id"),
    "nba": dict(name="NBA Elo game records (FiveThirtyEight)", design="sports results, one leaderboard per season", licence="CC-BY-4.0",
                version="github fivethirtyeight/data commit 4c1ff5e3aef1816ae04af63218015066e186c147", cluster="game date"),
}
dr = []
for d, f in files.items():
    p = os.path.join(args.data, f)
    row = dict(key=d, **meta[d], file=f, sha256=sha(p) if os.path.exists(p) else "missing", bytes=os.path.getsize(p) if os.path.exists(p) else None)
    if len(e1):
        g = e1[e1.ds == d]
        if len(g): row.update(slices=g["slice"].nunique(), items_median=int(np.median([len(set(h.a) | set(h.b)) for _, h in g.groupby("slice")])),
                   votes_median_N=float(g.groupby("slice").N.first().median()), votes_total_N=float(g.groupby("slice").N.first().sum()),
                   tie_rate_median=float(g.groupby("slice").tie_rate.first().median()), pair_conclusions=len(g),
                   graph_density_direct=float((g.direct > 0).mean()))
    dr.append(row)
pd.DataFrame(dr).to_csv(os.path.join(T, "datasets.csv"), index=False)
print("tables written:", sorted(os.listdir(T)))
