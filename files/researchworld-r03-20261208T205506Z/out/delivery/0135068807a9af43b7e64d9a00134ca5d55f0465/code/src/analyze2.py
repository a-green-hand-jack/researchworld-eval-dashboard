"""Second-stage summaries: small boards (exhaustive), category-shift, synthetic checks, and the decisions table.
usage: python3 -I analyze2.py RAW_DIR SYNTH_DIR OUT_DIR   (after analyze.py has written OUT_DIR/*.csv)"""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd

raw, synth, out = sys.argv[1:4]
rng = np.random.default_rng(0)
BOOT = 500
IMPN = {"colmean": "colmean", "offset": "offset", "ridge": "ridge", "knn": "knn", "fa": "ppca-pa"}
SELN = {"random": "random-expected", "oracle": "oracle-hindsight", "worst": "worst-subset", "wrapper_exh": "wrapper-exhaustive", "ours": "ours-pvgreedy", "none": "none"}

# ----------------------------------------------------------------------------- small boards
rows, pair_rows = [], []
for f in sorted(glob.glob(f"{raw}/*__small.parquet")):
    board = os.path.basename(f).split("__")[0]
    d = pd.read_parquet(f)
    fams = np.sort(d.family.unique())
    W = rng.multinomial(len(fams), np.ones(len(fams)) / len(fams), size=BOOT).astype(float)
    W = np.vstack([np.ones(len(fams)), W])
    # per config: family sums over targets-sets T (average over T by summing)
    g = d.groupby(["selector", "imputer", "k", "family"])[["sse_pts", "n"]].sum().reset_index()
    nT = d["T"].nunique()
    P = {}
    for key, gg in g.groupby(["selector", "imputer", "k"]):
        s = gg.set_index("family").reindex(fams)
        P[key] = (s.sse_pts.values, s.n.values)
    def rmse(key):
        s, n = P[key]
        return np.sqrt((W @ s) / (W @ n))
    for (sel, imp, k), _ in P.items():
        r = rmse((sel, imp, k)); rows.append(dict(board=board, selector=SELN[sel], imputer=IMPN[imp], k=k, n_T_sets=nT,
                                                  rmse=r[0], lo=np.percentile(r[1:], 2.5), hi=np.percentile(r[1:], 97.5)))
    ks = sorted({k for (_, _, k) in P if k > 0})
    for k in ks:
        for imp in ("ridge", "fa", "knn", "offset"):
            for a_, b_, cid in (("random", "oracle", "gap-random-minus-oracle"), ("random", "wrapper_exh", "random-minus-wrapper-exh"), ("random", "ours", "random-minus-ours-pa")):
                if ("random", imp, k) in P and (b_, imp, k) in P:
                    dd = rmse((a_, imp, k)) - rmse((b_, imp, k))
                    pair_rows.append(dict(board=board, contrast_id=cid, imputer=IMPN[imp], k=k, diff=dd[0], lo=np.percentile(dd[1:], 2.5), hi=np.percentile(dd[1:], 97.5), n_clusters=len(fams)))
        # H5: offset vs best other imputer under random-expected S
        cands = [(rmse(("random", i, k))[0], i) for i in ("ridge", "fa", "knn")]
        best = min(cands)[1]
        dd = rmse(("random", "offset", k)) - rmse(("random", best, k))
        rb = rmse(("random", best, k))[0]
        pair_rows.append(dict(board=board, contrast_id="C2-offset-vs-best:" + IMPN[best], imputer="offset-minus-best", k=k, diff=dd[0], lo=np.percentile(dd[1:], 2.5),
                              hi=np.percentile(dd[1:], 97.5), n_clusters=len(fams), margin=min(0.5, 0.05 * rb)))
pd.DataFrame(rows).to_csv(f"{out}/small_boards_curves.csv", index=False)
pd.DataFrame(pair_rows).to_csv(f"{out}/small_boards_paired.csv", index=False)

# ----------------------------------------------------------------------------- category shift (descriptive; per held-out target category)
dirs = glob.glob(f"{raw}/mteb_eng__lfo__category_s*")
if dirs:
    pcs = []
    for dd_ in dirs:
        x = pd.read_parquet(f"{dd_}/per_case.parquet"); pcs.append(x)
    pc = pd.concat(pcs)
    sp = pd.read_pickle(f"{dirs[0]}/splits.pkl")
    cat = pd.read_csv("results/boards/mteb_eng_tasks.csv").category.values
    split_cat = {i: cat[T][0] for i, (P_, T) in enumerate(sp)}
    pc["target_category"] = pc.split.map(split_cat)
    pc["pool"] = pc.split.map(lambda i: len(sp[i][0]))
    r = (pc.groupby(["target_category", "selector", "imputer", "k"]).mse_pts.mean().pipe(np.sqrt).rename("rmse").reset_index())
    r["n_splits"] = pc.groupby(["target_category", "selector", "imputer", "k"]).split.nunique().values
    r.to_csv(f"{out}/category_shift_curves.csv", index=False)

# ----------------------------------------------------------------------------- synthetic summaries
if os.path.isdir(synth):
    t1 = pd.read_csv(f"{synth}/t1_recovery.csv")
    c = pd.read_csv(f"{synth}/t2_cells.csv"); t4 = pd.read_csv(f"{synth}/t4_greedy.csv"); t5 = pd.read_csv(f"{synth}/t5_finiteM.csv")
    law = pd.read_csv(f"{synth}/t2_law.csv")
    S = {}
    S["t1_n"] = len(t1); S["t1_max_abs_z"] = float(t1.z.abs().max()); S["t1_max_rel_err"] = float(((t1.mc - t1.t1).abs() / t1.t1).max())
    S["t1_frac_within_2se"] = float((t1.z.abs() < 2).mean())
    for e in (0.5, 1.0):
        r = (c[f"k_eps_obs_{e}"] / c[f"k_eps_pred_{e}"]).replace([np.inf, -np.inf], np.nan).dropna()
        S[f"k_eps_{e}_n"] = len(r); S[f"k_eps_{e}_median_ratio"] = float(r.median()); S[f"k_eps_{e}_frac_within_x2"] = float(((r >= .5) & (r <= 2)).mean())
    r = (c.k_G_obs / c.k_G_pred).replace([np.inf, -np.inf], np.nan).dropna()
    S["k_G_n"] = len(r); S["k_G_median_ratio"] = float(r.median()); S["k_G_frac_within_x2"] = float(((r >= .5) & (r <= 2)).mean())
    S["k_G_never_reached_frac"] = float(c.k_G_obs.isna().mean())
    sl = c.slope.dropna(); bs = [rng.choice(sl.values, len(sl)).mean() for _ in range(2000)]
    S["slope_mean"] = float(sl.mean()); S["slope_median"] = float(sl.median()); S["slope_ci_lo"] = float(np.percentile(bs, 2.5)); S["slope_ci_hi"] = float(np.percentile(bs, 97.5)); S["slope_n_cells"] = len(sl)
    S["t4_min_ratio"] = float(t4.ratio.min()); S["t4_median_ratio"] = float(t4.ratio.median()); S["t4_bound_median"] = float(t4.bound.median()); S["t4_violations"] = int((t4.ratio < t4.bound).sum())
    pd.Series(S).to_csv(f"{out}/synthetic_summary.csv", header=["value"])
    c["coh_bin"] = pd.cut(c.mu, [0, 3, 8, 14, 100], labels=["mu<3", "3-8", "8-14", ">14"])
    cb = c.groupby(["coh_bin", "spread_h"], observed=True)[["gap_rel_greedy", "gap_random_minus_qr", "gap_random_minus_greedy"]].agg(["mean", "std", "count"])
    cb.columns = [f"{a}_{b}" for a, b in cb.columns]
    cb.reset_index().to_csv(f"{out}/synthetic_t3_coherence_bins.csv", index=False)
    t5.groupby(["M", "k"]).mean(numeric_only=True).reset_index().to_csv(f"{out}/synthetic_t5_by_M.csv", index=False)
    cells = law.copy(); cells["err_over_floor_minus_1"] = cells.exc_random / cells["floor"]; cells["r_over_k"] = cells.r_eff / cells.k
    cells.rename(columns={"exc_random": "excess_random", "floor": "floor_mse"}).to_csv(f"{out}/synthetic_cells.csv", index=False)
    t1.to_csv(f"{out}/synthetic_t1_recovery.csv", index=False)
print("done")

# ----------------------------------------------------------------------------- decisions (rules of the Brief applied as written)
def within2(o, p):
    return bool(np.isfinite(o) and np.isfinite(p) and p > 0 and 0.5 <= o / p <= 2)

dec = []
if os.path.exists(f"{out}/summary_paired.csv"):
    P_ = pd.read_csv(f"{out}/summary_paired.csv"); KG_ = pd.read_csv(f"{out}/kG_table.csv"); BP_ = pd.read_csv(f"{out}/board_params.csv")
    C5_ = pd.read_csv(f"{out}/c5_slopes.csv"); C5_ = C5_[C5_.variant == "main"]
    for (board, split), g in P_.groupby(["board", "split"]):
        if split == "lfo-category-shift":
            continue
        bp = BP_[(BP_.board == board) & (BP_.split == split)]
        r_pa = int(bp[bp.rank_rule == "pa"].rhat.iloc[0]); r_cv = int(bp[bp.rank_rule == "cv"].rhat.iloc[0])
        cfgs = {"C1": ("pre-specified: ppca-pa, PA rank", r_pa), "C1-posthoc-cv-rank": ("POST-HOC: ppca-cv, CV rank (chosen after a pilot on mteb_eng seed-0 split 0)", r_cv)}
        for cid, (what, r) in cfgs.items():
            x = g[(g.contrast_id == cid) & (g.k >= r) & (g.k <= 2 * r)]
            if len(x):
                verdict = "supported" if (x.lo > 0).all() else ("refuted (ours worse, CI excludes 0)" if (x.hi < 0).any() and not (x.lo > 0).any() else "not supported (CI includes 0 or mixed)")
                y = g[(g.contrast_id == cid) & (g.k >= 3 * r)]
                closes = bool(len(y) and ((y.lo > -y.margin) & (y.hi < y.margin)).all())
                dec.append(dict(id="H2/C1", board=board, split=split, what=what, k_range=f"[{r},{2*r}]", estimate=f"mean paired diff random-ours = {x['diff'].mean():.2f} score pts",
                                ci=f"min lo {x.lo.min():.2f}, max hi {x.hi.max():.2f}", rule="CI of paired RMSE diff excludes 0 for every grid k in [rhat,2rhat]", verdict=verdict,
                                extra=f"gap closes (CI within margin) for k>=3rhat: {closes}", computed_on=f"{board} {split}, family-cluster bootstrap"))
        for tag, r in (("ppca-pa", r_pa), ("ppca-cv", r_cv)):
            x = g[g.contrast_id.str.startswith(f"C1p-{tag}-") & (g.k >= r) & (g.k <= 2 * r)]
            if len(x):
                v = "supported" if (x.lo > 0).all() else ("refuted (a simple design is better, CI excludes 0 at some k)" if (x.hi < 0).any() and not (x.lo > 0).any() else "not supported (CI includes 0 or mixed)")
                dec.append(dict(id="K2/C1p", board=board, split=split, what=f"ours ({tag}{'; POST-HOC CV rank' if tag.endswith('cv') else ''}) vs best simple design (QR/reliability/wrapper, hindsight choice)", k_range=f"[{r},{2*r}]",
                                estimate=f"mean paired diff simple-ours = {x['diff'].mean():.2f} pts; comparators: {sorted(set(x.contrast_id.str.split(':').str[1]))}", ci=f"min lo {x.lo.min():.2f}, max hi {x.hi.max():.2f}",
                                rule="CI of paired RMSE diff excludes 0 (>0) at every grid k in [rhat,2rhat]; comparator chosen by held-out point RMSE (favours the comparator)", verdict=v, extra="training-side comparator choice not run", computed_on=f"{board} {split}"))
        for tag, r in (("ppca-pa", r_pa), ("ppca-cv", r_cv)):
            x = g[g.contrast_id.str.startswith(f"C1p-train-{tag}-") & (g.k >= r) & (g.k <= 2 * r)]
            if len(x):
                v = "supported" if (x.lo > 0).all() else ("refuted (the training-side-chosen simple design is better, CI excludes 0 at some k)" if (x.hi < 0).any() and not (x.lo > 0).any() else "not supported (CI includes 0 or mixed)")
                dec.append(dict(id="K2/C1p-train", board=board, split=split, what=f"ours ({tag}{'; POST-HOC CV rank' if tag.endswith('cv') else ''}) vs best simple design chosen on TRAINING-side nested error (Brief's C1')", k_range=f"[{r},{2*r}]",
                                estimate=f"mean paired diff simple-ours = {x['diff'].mean():.2f} pts", ci=f"min lo {x.lo.min():.2f}, max hi {x.hi.max():.2f}",
                                rule="CI of paired RMSE diff (comparator - ours) excludes 0 (>0) at every grid k in [rhat,2rhat]; comparator = lowest training-side LOMO-ridge error among QR/reliability/wrapper per (split, family, k)",
                                verdict=v, extra="", computed_on=f"{board} {split}"))
        for imp in ("ppca-cv", "ppca-pa", "ridge"):
            r = r_cv if imp != "ppca-pa" else r_pa
            x = g[(g.contrast_id == f"C3-{imp}") & (g.k >= r) & (g.k <= 3 * r)]
            if len(x):
                eq = ((x.lo > -x.margin) & (x.hi < x.margin)).all()
                better = (x.lo > 0).any(); worse = (x.hi < 0).any()
                v = "equivalent (95% CI within margin at every k)" if eq else ("strat-category better than random at some k (CI excludes 0), not equivalent" if better and not worse else ("random better" if worse and not better else "inconclusive"))
                dec.append(dict(id="H3/C3", board=board, split=split, what=f"strat-category vs random, imputer {imp}", k_range=f"[{r},{3*r}]", estimate=f"mean diff random-strat = {x['diff'].mean():.2f} pts",
                                ci=f"lo {x.lo.min():.2f} .. hi {x.hi.max():.2f}; margin {x.margin.min():.2f}", rule="TOST-style: 95% CI (stricter than 90%) inside +-min(0.5pt,5% RMSE_random)", verdict=v, extra="", computed_on=f"{board} {split}"))
        x = g[(g.contrast_id == "X-ours-cv-vs-wrapper-ppca-cv") & (g.k >= r_cv) & (g.k <= 3 * r_cv)]
        if len(x):
            eq = ((x.lo > -x.margin) & (x.hi < x.margin)).all()
            v = "equivalent (95% CI within margin at every k)" if eq else ("wrapper better than ours-cv at some k (CI excludes 0), not equivalent" if (x.lo > 0).any() and not (x.hi < 0).any() else ("ours-cv better than wrapper at some k (CI excludes 0), not equivalent" if (x.hi < 0).any() and not (x.lo > 0).any() else "inconclusive"))
            dec.append(dict(id="K2/TOST-wrapper-vs-ours-cv", board=board, split=split, what="ours-pvgreedy-cv (label-free, CV rank; POST-HOC) vs wrapper, imputer ppca-cv", k_range=f"[{r_cv},{3*r_cv}]",
                            estimate=f"mean paired diff ours-cv minus wrapper = {x['diff'].mean():.2f} pts (negative: ours-cv has lower RMSE)", ci=f"lo {x.lo.min():.2f} .. hi {x.hi.max():.2f}; margin {x.margin.min():.2f}",
                            rule="TOST-style: 95% CI inside +-min(0.5pt,5% RMSE_a) at every grid k (the H3 margin)", verdict=v, extra="", computed_on=f"{board} {split}"))
        x = g[g.contrast_id.str.startswith("C2") & (g.k >= r_cv)]
        if len(x):
            ok = (x.hi <= x.margin).all()
            dec.append(dict(id="H5/C2", board=board, split=split, what="offset (rank-1) vs best other imputer under random S", k_range=f">= {r_cv}", estimate=f"mean diff offset-best = {x['diff'].mean():.2f} pts",
                            ci=f"lo {x.lo.min():.2f} .. hi {x.hi.max():.2f}; margin ~{x.margin.mean():.2f}", rule="supported if CI upper bound <= margin for all k>=rhat", verdict="supported" if ok else "refuted", extra="", computed_on=f"{board} {split}"))
    # H1 per real board (random S, ppca-cv, T2 predictions with CV-rank plug-in; also PA rank)
    for (board, split), g in KG_.groupby(["board", "split"]):
        if split == "lfo-category-shift":
            continue
        for rule, imp in (("cv", "ppca-cv"), ("pa", "ppca-pa")):
            bp = BP_[(BP_.board == board) & (BP_.split == split) & (BP_.rank_rule == rule)].iloc[0]
            r = g[(g.imputer == imp) & (g.selector == "random")]
            if not len(r):
                continue
            r = r.iloc[0]
            ke = {e: (r[f"k_eps_{e}"], bp[f"k_eps_pred_{e}"]) for e in (0.5, 1.0)}
            kg = (r.k_G, bp.k_G_pred)
            s = C5_[(C5_.board == board) & (C5_.split == split) & (C5_.rank_rule == rule) & (C5_.imputer == imp)]
            sl = s.iloc[0] if len(s) else None
            w = [f"k_eps{e} {'ok' if within2(*v) else 'outside x2'}" for e, v in ke.items()] + [f"k_G {'ok' if within2(*kg) else 'outside x2'}"]
            ok = all(within2(*v) for v in ke.values()) and within2(*kg) and sl is not None and sl.lo <= 1 <= sl.hi
            w.append("slope CI contains 1" if (sl is not None and sl.lo <= 1 <= sl.hi) else "slope CI excludes 1")
            dec.append(dict(id="H1/C5", board=board, split=split, what=f"random S, {imp}, rhat={int(bp.rhat)} ({rule})", k_range="grid",
                            estimate=f"k_eps0.5 obs/pred={ke[0.5][0]}/{ke[0.5][1]}; k_eps1.0 obs/pred={ke[1.0][0]}/{ke[1.0][1]}; k_G obs/pred={kg[0]}/{kg[1]:.1f}",
                            ci=(f"slope {sl.slope:.2f} [{sl.lo:.2f},{sl.hi:.2f}]" if sl is not None else "slope n/a"), rule="all k within x2 of prediction and slope CI contains 1",
                            verdict="supported" if ok else "not supported: " + "; ".join(w), extra="floor = full-pool imputer (real data)", computed_on=f"{board} {split}"))
    c4 = f"{out}/c4_kG_lfo_vs_lomo.csv"
    if os.path.exists(c4):
        for _, r in pd.read_csv(c4).iterrows():
            v = "supported" if (r.lo > 0) else ("refuted (CI entirely below 0)" if r.hi < 0 else "not supported (CI includes 0)")
            dec.append(dict(id="H4/C4", board=r.board, split="lfo-vs-lomo", what=f"{r.selector}/{r.imputer}", k_range="k_G", estimate=f"k_G LFO {r.kG_lfo} vs LOMO {r.kG_lomo}, diff {r['diff']}",
                            ci=f"[{r.lo},{r.hi}] (finite bootstrap draws {r.frac_finite:.2f})", rule="k_G(LFO)-k_G(LOMO) CI excludes 0 (>0)", verdict=v, extra="bootstrap over families, same resample", computed_on=r.board))
if os.path.exists(f"{out}/small_boards_paired.csv"):
    s = pd.read_csv(f"{out}/small_boards_paired.csv")
    for board, g in s[s.contrast_id.str.startswith("C2")].groupby("board"):
        g = g[g.k >= 2]
        ok = (g.hi <= g.margin).all()
        dec.append(dict(id="H5/C2", board=board, split="small-board-exhaustive", what="offset vs best other imputer, random-expected S", k_range=">=2", estimate=f"mean diff = {g['diff'].mean():.2f} pts",
                        ci=f"lo {g.lo.min():.2f} .. hi {g.hi.max():.2f}", rule="CI upper <= margin for all k", verdict="supported" if ok else "refuted/not supported", extra="no k-law claimed (N too small)", computed_on=f"{board}, all T (size {2 if board!='helm_core' else 3}) x all S"))
D_ = pd.DataFrame(dec)
def _status(r):
    txt = f"{r.what} {r.verdict}".lower()
    posthoc = ("post-hoc" in txt) or ("ppca-cv" in txt) or ("(cv)" in txt) or ("-cv" in str(r.what)) or ("cv rank" in txt)
    if not posthoc:
        return "confirmatory (pre-specified)"
    outside = r.board in ("mteb_mult", "helm_fine")
    return "post-hoc CV rank; board outside the pilot (the rank rule was chosen on mteb_eng seed-0)" if outside else \
           "post-hoc CV rank; pilot board or sharing its data (mteb_eng, eng_clean, LOMO)"
D_["status"] = D_.apply(_status, axis=1)
D_.to_csv(f"{out}/decisions.csv", index=False)
print("decisions", len(dec))
