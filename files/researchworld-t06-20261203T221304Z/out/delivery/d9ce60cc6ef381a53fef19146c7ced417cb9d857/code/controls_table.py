"""controls.csv: matched contrasts. Every contrast is paired by claim (same (rank_i, rank_j) pair, same family = removal, vote unit, both arms z >= 2, both uncensored),
statistic = mean over draws then median over claims of the difference in log kappa_m (N_eff from the model-based SE) and log tau_N; interval = 95% percentile bootstrap
over (claims, draws). evidence: causal_by_construction when the contrast changes one design factor on identical items / models / N by construction; otherwise descriptive."""
import numpy as np, pandas as pd, itertools
import analysis_load as L

RES = "/hutian/repo/results"; SEED = 20261204; B = 2000
rng = np.random.default_rng(SEED)


def prep(f, fam="remove"):
    d = pd.read_csv(f)
    if "se_model" not in d: raise SystemExit(f"{f}: no se_model column (rerun the control with the current code)")
    d["Neff_model"] = 4.0 / d.se_model ** 2
    d = d[(d.family == fam) & d.k_best.notna()].copy()
    d["lk"] = np.log(d.k_best / (d.z_vote * np.sqrt(d.Neff_model))); d["ltau"] = np.log(d.k_best / (d.z_vote * np.sqrt(d.N)))
    d["pair"] = d.rank_i.astype(str) + "-" + d.rank_j.astype(str)
    if "draw" not in d: d["draw"] = 0
    return d


def contrast(a, b, ycols=("lk", "ltau")):
    """arm a minus arm b, paired by pair & draw index (draw-wise when both arms have draws, else the single arm is repeated)."""
    a = a[a.z_vote >= 2]; b = b[b.z_vote >= 2]
    out = {}
    pairs = sorted(set(a.pair) & set(b.pair))
    if not pairs: return None
    for y in ycols:
        pa = a.groupby("pair")[y].agg(list); pb = b.groupby("pair")[y].agg(list)
        diffs = {p: np.mean(pa[p]) - np.mean(pb[p]) for p in pairs}
        ma = {p: np.array(pa[p]) for p in pairs}; mb = {p: np.array(pb[p]) for p in pairs}
        est = float(np.median(list(diffs.values())))
        bs = []
        for _ in range(B):
            sel = rng.choice(len(pairs), len(pairs))
            vals = []
            for s in sel:
                p = pairs[s]
                vals.append(rng.choice(ma[p], len(ma[p])).mean() - rng.choice(mb[p], len(mb[p])).mean())
            bs.append(np.median(vals))
        out[y] = (est, *np.percentile(bs, [2.5, 97.5]))
    out["n_pairs"] = len(pairs)
    return out


def row(control, level, desc, c, evidence, synthetic=False):
    if c is None: return None
    return dict(control=control, level=level, contrast=desc, delta_log_kappa=c["lk"][0], delta_log_kappa_lo=c["lk"][1], delta_log_kappa_hi=c["lk"][2],
                delta_tau=float(np.exp(c["ltau"][0]) - 1), delta_log_tau=c["ltau"][0], delta_log_tau_lo=c["ltau"][1], delta_log_tau_hi=c["ltau"][2],
                n_claims=c["n_pairs"], evidence=evidence, synthetic=synthetic, unit="vote", model_form="bt_half_win", seed=SEED,
                interval="95% percentile bootstrap over claims and draws, 2000 resamples")


def build(OUT):
    rows = []
    lab = prep(f"{RES}/controls/label.csv"); ms = prep(f"{RES}/controls/mt_sub.csv"); am = prep(f"{RES}/controls/ar_map6.csv"); ab = prep(f"{RES}/controls/ar_best6.csv")
    v = lambda d, name: d[d.variant == name] if "variant" in d else d
    # label-source contrast
    rows.append(row("label_contrast", "identical items, N equal", "GPT-4 judge labels on the items that have human votes minus ONE random human vote per item (100 draws); same models, same items",
                    contrast(v(lab, "gpt4_on_human_items"), v(lab, "human_one_per_item")), "causal_by_construction"))
    rows.append(row("label_contrast", "all votes of each source", "GPT-4 (N=2400) minus human (N=3355), full tables; items and N differ", contrast(v(lab, "gpt4_all"), v(lab, "human_all")), "descriptive"))
    rows.append(row("label_contrast", "human: all votes vs one per item", "human all votes minus one random human vote per item (repeat-judgment effect)",
                    contrast(v(lab, "human_all"), v(lab, "human_one_per_item")), "causal_by_construction"))
    # crowd vs expert on matched model set / N
    a13 = ab[ab.variant == "arena_best6_N1367"]; a33 = ab[ab.variant == "arena_best6_N3355"]
    rows.append(row("matched_model_set", "6 models, N=1367 (Arena mapped to the MT-Bench models, full)", "Arena (crowd) with the 6 MT-Bench models minus MT-Bench human subsampled to N=1367 (100 draws)",
                    contrast(am, ms), "descriptive"))
    rows.append(row("matched_model_set", "6 best-connected Arena models, N=1367", "Arena (crowd, subsample) minus MT-Bench human subsample, same N; claims matched by rank pair", contrast(a13, ms), "descriptive"))
    rows.append(row("matched_model_set", "6 best-connected Arena models, N=3355", "Arena (crowd, subsample N=3355) minus MT-Bench human (all 3355 votes)", contrast(a33, v(lab, "human_all")), "descriptive"))
    # matched N within a design
    rows.append(row("matched_N", "MT-Bench human: N=1367 vs 3355", "human subsample N=1367 minus all 3355 votes (kappa should not move if N_eff absorbs N)", contrast(ms, v(lab, "human_all")), "causal_by_construction"))
    rows.append(row("matched_N", "Arena 6 models: N=1367 vs 3355", "Arena subsample N=1367 minus N=3355 (same 6 models)", contrast(a13, a33), "causal_by_construction"))
    # NBA seasons
    d = L.load(); d = d[(d.unit == "vote") & (d.family == "remove") & (d.design == "nba") & (d.z_vote >= 2) & d.k_best.notna()].copy()
    d["lk"] = np.log(d.k_best / (d.z_vote * np.sqrt(d.Neff_model))); d["ltau"] = np.log(d.k_best / (d.z_vote * np.sqrt(d.N)))
    ref_k, ref_t = d.lk.median(), d.ltau.median()
    for s, g in d.groupby("dataset"):
        bk = [np.median(rng.choice(g.lk.values, len(g))) for _ in range(500)]; bt_ = [np.median(rng.choice(g.ltau.values, len(g))) for _ in range(500)]
        rows.append(dict(control="nba_season", level=s, contrast="season median minus the median over all NBA claims (z >= 2)", delta_log_kappa=float(g.lk.median() - ref_k),
                         delta_log_kappa_lo=float(np.percentile(bk, 2.5) - ref_k), delta_log_kappa_hi=float(np.percentile(bk, 97.5) - ref_k), delta_tau=float(np.exp(g.ltau.median() - ref_t) - 1),
                         delta_log_tau=float(g.ltau.median() - ref_t), delta_log_tau_lo=float(np.percentile(bt_, 2.5) - ref_t), delta_log_tau_hi=float(np.percentile(bt_, 97.5) - ref_t),
                         n_claims=len(g), evidence="descriptive", synthetic=False, unit="vote", model_form="bt_half_win", seed=SEED, interval="95% percentile bootstrap over claims, 500 resamples"))
    # synthetic factors
    s = pd.concat([pd.read_csv(f) for f in glob_synth()], ignore_index=True)
    s = s[(s.family == "remove") & (s.z_vote >= 2) & s.k_best.notna()].copy()
    s["Neff_model"] = 4.0 / s.se_model ** 2
    s["lk"] = np.log(s.k_best / (s.z_vote * np.sqrt(s.Neff_model))); s["ltau"] = np.log(s.k_best / (s.z_vote * np.sqrt(s.N))); s["lz"] = np.log(s.z_vote)
    s["ds"] = s.cell.astype(str) + "_" + s.seed.astype(str)
    fac = [("N_", 2000), ("P_", 6), ("nu", 0.0), ("alpha", 0.0)]
    def design(df):
        cols, names = [np.ones(len(df)), df.lz.values], []
        for f, ref in fac:
            for lv in sorted(df[f].unique()):
                if lv != ref: cols.append((df[f] == lv).values.astype(float)); names.append((f, lv))
        return np.column_stack(cols), names
    def coef(df, y):
        X, names = design(df); b = np.linalg.lstsq(X, df[y].values, rcond=None)[0]; return b[2:], names
    bk, names = coef(s, "lk"); bt_, _ = coef(s, "ltau")
    ids = {k: np.asarray(v) for k, v in s.reset_index(drop=True).groupby("ds").indices.items()}
    keys = list(ids); sr = s.reset_index(drop=True)
    BK, BT = [], []
    for _ in range(500):
        pick = rng.choice(len(keys), len(keys)); ix = np.concatenate([ids[keys[p]] for p in pick]); df = sr.iloc[ix]
        try:
            BK.append(coef(df, "lk")[0]); BT.append(coef(df, "ltau")[0])
        except Exception: pass
    BK, BT = np.array(BK), np.array(BT)
    for n_, (f, lv) in enumerate(names):
        rows.append(dict(control="synthetic_factor", level=f"{f}={lv} (reference {dict(fac)[f]})", contrast="OLS coefficient of the factor level on log kappa_m (and log tau_N), adjusted for log z and the other factors",
                         delta_log_kappa=float(bk[n_]), delta_log_kappa_lo=float(np.percentile(BK[:, n_], 2.5)), delta_log_kappa_hi=float(np.percentile(BK[:, n_], 97.5)), delta_tau=float(np.exp(bt_[n_]) - 1),
                         delta_log_tau=float(bt_[n_]), delta_log_tau_lo=float(np.percentile(BT[:, n_], 2.5)), delta_log_tau_hi=float(np.percentile(BT[:, n_], 97.5)), n_claims=len(s),
                         evidence="causal_by_construction", synthetic=True, unit="vote", model_form="bt_half_win", seed=SEED,
                         interval="95% percentile bootstrap over synthetic data sets (cell x data seed), 500 resamples"))
    t = pd.DataFrame([r for r in rows if r is not None])
    import os
    if os.path.exists(f"{RES}/controls/qboot_summary.csv"):   # question-level intervals (controls_qboot.py), MT-Bench contrasts only; other rows NaN
        t = t.merge(pd.read_csv(f"{RES}/controls/qboot_summary.csv"), on=["control", "level"], how="left")
    t.to_parquet(f"{OUT}/controls.parquet", compression="zstd", index=False); t.to_csv(f"{OUT}/controls.csv", index=False); print("controls", len(t)); return t


def glob_synth():
    import glob
    return glob.glob(f"{RES}/synth/*.csv")
