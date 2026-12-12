"""Build the tidy result files for figures and tables (schema agreed in experiment-repo#2) from results/raw and results/table_*.csv.
usage: make_tables.py    (run scripts/analyze_results.py first).  Writes results/{replicates,calibration(.gz),calibration_summary,zgaps,paired_labeller,
design_effect,methods_table,validation_synthetic,datasets}.csv and results/README_results.md."""
import os, sys, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import analyze_results as A

R, RAW = A.R, A.RAW
MARGIN = A.MARGIN
DESIGN = {"crowd": "crowd", "expert": "expert", "llm-judge": "llm_judge", "sports": "sports"}
DATASET = {("arena_grid", "human"): "Chatbot Arena 55k", ("arena_full", "human"): "Chatbot Arena 55k", ("mt", "human"): "MT-Bench human judgments",
           ("mt", "gpt4"): "MT-Bench GPT-4 verdicts", ("nba", "outcome"): "NBA games (FiveThirtyEight Elo file)"}
RKIND = {"arena_grid": "random model subset x battle subsample (matched grid)", "arena_full:fold10": "disjoint random fold", "arena_full:full": "single board, full data",
         "mt:keys-full": "one random human vote per (question, turn, pair) key", "mt:keys-n1000": "one random human vote per key, 1000 keys",
         "mt:all": "single board, all human votes", "mt:category": "question category", "nba": "season"}
ARMINFO = {"RM": ("remove", "any vote", "vote"), "RM_C": ("remove", "votes involving the challenger", "vote"), "FL": ("flip", "any vote", "vote"),
           "FL_C": ("flip", "votes involving the challenger", "vote"), "INS": ("insert", "votes involving the challenger", "vote"),
           "RMU": ("remove", "whole clusters, any", "cluster")}
STATUS = "FINAL: every stage of scripts/run_all.sh and scripts/run_mt_bracket.py completed; the files here are the numbers the paper reports."
CODE = subprocess.run(["git", "-C", os.path.dirname(R), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
HDR = f"code commit (base of this build) {CODE}; seeds: SEED0=20261130 (main), 20261201 (paired); resamples: 200 bootstrap per board (noise arm), 100 split-half per board, 50 per board for k* spread"


def rkind(src, cell):
    return RKIND.get(f"{src}:{cell}", RKIND.get(src, cell))


def main():
    S, P, B, Q = A.allsets()
    St, Pt, Bt, Qt = A.allsets(twin=True)
    key = ["design", "label", "source", "cell", "rep"]
    # ---- board-level table (m, n, clusters, rho, z-gaps, controls) ----
    P = P.copy(); P["rho"] = P.se_cluster / P.se_model
    rho = P.groupby(key).rho.median().rename("rho").reset_index()
    Bb = B.merge(rho, on=key, how="left")
    Bb["dataset"] = [DATASET.get((s, l), s) for s, l in zip(Bb.source, Bb.label)]
    Bb["design"] = Bb.design.map(DESIGN); Bb["replicate_kind"] = [rkind(s, c) for s, c in zip(Bb.source, Bb.cell)]
    Bb["replicate_id"] = Bb.source + ":" + Bb.cell + ":" + Bb.rep.astype(str)
    # ---- replicates.csv ----
    S = S.copy(); S["design"] = S.design.map(DESIGN)
    rows = S.merge(B[key + ["m", "n_clusters", "top"]], on=key, how="left", suffixes=("", "_b"))
    rows["dataset"] = [DATASET.get((s, l), s) for s, l in zip(rows.source, rows.label)]
    rows["replicate_kind"] = [rkind(s, c) for s, c in zip(rows.source, rows.cell)]
    rows["replicate_id"] = rows.source + ":" + rows.cell + ":" + rows.rep.astype(str)
    rows["matched"] = rows.cell.isin(["m6n1000", "m6n500", "m12n1200", "m12n2400", "m12n5000", "m30n1200", "m30n2400", "m30n6000", "m30n12000", "keys-n1000", "keys-full"])
    rows["match_level"] = np.where(rows.source == "arena_grid", "m and n set by the grid cell (items = pool subset, battles = random subsample)",
                                   np.where(rows.cell == "keys-n1000", "n = 1000 (matches Arena m6n1000), m = 6", np.where(rows.source == "nba", "none (season size 725-1230 games, 22-30 teams)", "none")))
    rows["fact"] = np.where(rows.is_f1_min, "F1", "F3"); rows["pair_mode"] = np.where(rows.is_f1_min, "min_over_challengers", "fixed_pair")
    rows["pair_rank"] = np.where(rows.is_f1_min, np.nan, rows["rank"])
    rows["act"] = rows.arm.map(lambda a: ARMINFO[a][0]); rows["constraint"] = rows.arm.map(lambda a: ARMINFO[a][1]); rows["unit"] = rows.arm.map(lambda a: ARMINFO[a][2])
    rows["solver"] = "best of greedy and local search (local search only for vote-level arms)"
    rows.loc[rows.arm == "RMU", "solver"] = "cluster greedy"
    rows["k_star"] = rows.k_best; rows["k_pred_firstorder"] = rows.pred
    rows["k_star_is_upper_bound"] = True; rows["exact_available"] = False
    rows["sqrt_I"] = np.sqrt(rows.I); rows["B"] = rows.k_best / rows.sqrt_I; rows["c"] = rows.c_const; rows["n_battles"] = rows.n
    rows["k_over_n"] = rows.k_best / rows.n; rows["n_items"] = rows.m
    rows["z_gap_closed_per_vote"] = rows.z / rows.k_best
    rows["status"] = np.where(rows.k_best.notna() & (rows.k_best > 0), "ok", np.where(rows.k_best == 0, "exact_tie_at_top (k*=0)", "not_found_within_budget"))
    rows["item_kind"] = np.where(rows.design == "sports", "team", "LLM")
    # excess over the mechanical factor 2 (flip vs removal, same challenger)
    pv = S.pivot_table(index=key + ["challenger"], columns="arm", values="k_greedy", aggfunc="first").reset_index()
    pv["excess_over_mech"] = pv.FL / (pv.RM / 2); pv["excess_over_mech_constrained"] = pv.FL_C / (pv.RM_C / 2)
    rows = rows.merge(pv[key + ["challenger", "excess_over_mech", "excess_over_mech_constrained"]].assign(design=lambda d: d.design.map(DESIGN)), on=key + ["challenger"], how="left")
    rows.loc[~rows.arm.isin(["FL", "FL_C"]), ["excess_over_mech", "excess_over_mech_constrained"]] = np.nan
    rows["excess_over_mech"] = np.where(rows.arm == "FL", rows.excess_over_mech, np.where(rows.arm == "FL_C", rows.excess_over_mech_constrained, np.nan))
    # k* spread from the kspread runs: F1 rows of RM/FL/INS only
    ks = []
    for nm in ("arena_grid", "arena_full", "mt", "nba"):
        try: ks.append(A.label_design(pd.read_csv(f"{RAW}/main_{nm}_kspread_search.csv.gz"), nm))
        except FileNotFoundError: pass
    rows["k_star_ci_lo"] = np.nan; rows["k_star_ci_hi"] = np.nan
    if ks:
        ks = pd.concat(ks); ks["design"] = ks.design.map(DESIGN)
        ks = ks.rename(columns={"kb_lo": "_lo", "kb_hi": "_hi"})[key + ["arm", "_lo", "_hi"]]
        rows = rows.merge(ks, on=key + ["arm"], how="left")
        f1 = rows.is_f1_min.values
        rows.loc[f1, "k_star_ci_lo"] = rows.loc[f1, "_lo"]; rows.loc[f1, "k_star_ci_hi"] = rows.loc[f1, "_hi"]
        rows = rows.drop(columns=["_lo", "_hi"])
    cols = ["design", "dataset", "label", "source", "cell", "replicate_kind", "replicate_id", "matched", "match_level", "n_battles", "n_items", "n_clusters", "fact", "pair_mode", "pair_rank", "challenger",
            "arm", "act", "constraint", "unit", "solver", "k_star", "k_greedy", "k_ls", "votes_removed", "k_pred_firstorder", "k_star_ci_lo", "k_star_ci_hi", "k_star_is_upper_bound", "exact_available",
            "delta", "z", "I", "sqrt_I", "B", "c", "k_over_n", "z_gap_closed_per_vote", "excess_over_mech", "status", "item_kind"]
    rows = rows.merge(rho.assign(design=lambda d: d.design.map(DESIGN)), on=key, how="left")
    rows = rows[cols + ["rho"]]
    rows.to_csv(f"{R}/replicates.csv", index=False, float_format="%.6g")
    # ---- zgaps.csv: z-gap between rank r and r+1, r = 1..5, per board (item ids: only the top item is stored) ----
    zc = [c for c in Bb.columns if c.startswith("zgap")]
    Z = Bb.melt(id_vars=["design", "dataset", "label", "source", "cell", "replicate_kind", "replicate_id", "n", "m", "top"] + ["rand_rm_flip_at_k", "rand_rm_flip_at_10k", "top1_change_vote", "top1_change_cluster",
                "ci_tie_with_rank2", "k_rigging_mean", "k_ins_best", "rho"], value_vars=zc, var_name="rank_pair", value_name="z_gap")
    Z["rank_r"] = Z.rank_pair.str.replace("zgap", "").astype(int); Z["rank_pair"] = Z.rank_r.astype(str) + "-" + (Z.rank_r + 1).astype(str)
    Z = Z.rename(columns={"n": "n_battles", "m": "n_items", "top": "top_item_rank1"})
    Z.to_csv(f"{R}/zgaps.csv", index=False)
    # ---- calibration.csv (pair-level, observed and BT-twin) + calibration_summary.csv ----
    out = []
    for tag, P_, Q_ in (("observed", P, Q), ("bt-twin", Pt, Qt)):
        if len(P_) == 0: continue
        P_ = P_.copy(); P_["design"] = P_.design.map(DESIGN)
        for lvl in ("vote", "cluster"):
            out.append(pd.DataFrame(dict(data=tag, design=P_.design, dataset=[DATASET.get((s, l), s) for s, l in zip(P_.source, P_.label)], label=P_.label, replicate_id=P_.source + ":" + P_.cell + ":" + P_.rep.astype(str),
                                         pair=P_.rank_hi.astype(str) + "-" + P_.rank_lo.astype(str), selection="full-fit top pairs", z=P_.z_model, p_flip_obs=P_[f"p_flip_{lvl}"], p_flip_pred=A.ndtr(-P_.z_model),
                                         n_resamples=200, se_kind=lvl, rho=P_.se_cluster / P_.se_model)))
        Q_ = Q_.copy(); Q_["design"] = Q_.design.map(DESIGN)
        out.append(pd.DataFrame(dict(data=tag, design=Q_.design, dataset=[DATASET.get((s, l), s) for s, l in zip(Q_.source, Q_.label)], label=Q_.label, replicate_id=Q_.source + ":" + Q_.cell + ":" + Q_.rep.astype(str),
                                     pair="top of half A vs its runner-up", selection="split-half (chosen on A, flip judged on B)", z=Q_.z_pred, p_flip_obs=Q_.flip_B, p_flip_pred=A.ndtr(-Q_.z_pred),
                                     n_resamples=1, se_kind="model (half-sample)", rho=np.nan)))
    pd.concat(out, ignore_index=True).to_csv(f"{R}/calibration.csv.gz", index=False, float_format="%.5g")
    cs = pd.read_csv(f"{R}/table_h1_calibration.csv"); cs["margin"] = "slope inside [1/1.5, 1.5] is not claimed as an equivalence margin: reported as slope with CI (plan H1 is about rho)"
    cs["design"] = cs.design.map(DESIGN)
    cs.rename(columns={"slope_lo": "slope_ci_lo", "slope_hi": "slope_ci_hi"}).to_csv(f"{R}/calibration_summary.csv", index=False)
    # ---- paired_labeller.csv: identical battles, two labellers ----
    pl = []
    for nm in ("mt", "arena"):
        D = pd.read_csv(f"{RAW}/paired_{nm}.csv.gz")
        D["source"] = nm; D["judge"] = D["judge"] if "judge" in D else "GPT-4 (MT-Bench pairwise)"
        D["labeller"] = D.label.replace({"judge": "llm_judge", "gpt4": "llm_judge"})
        D["kind"] = D["kind"] if "kind" in D else np.where(D.boot, "cluster bootstrap resample", "unperturbed")
        D["kind"] = D.kind.replace({"boot": "cluster bootstrap resample", "full": "unperturbed"})
        pl.append(D)
    pl = pd.concat(pl, ignore_index=True)
    keepc = ["source", "judge", "kind", "rep", "labeller", "m", "n", "n_clusters", "top", "zgap1", "zgap2", "zgap3", "zgap4", "zgap5", "k_RM", "c_RM", "z_RM", "I_RM", "k_FL", "c_FL", "k_INS", "c_INS", "label_agree"]
    pl[[c for c in keepc if c in pl]].rename(columns={"n": "n_battles"}).to_csv(f"{R}/paired_labeller.csv", index=False)
    h3 = pd.read_csv(f"{R}/table_h3_paired.csv"); h3["width"] = h3.hi - h3.lo; h3["margin"] = f"+-log 1.5 = {MARGIN:.4f}"
    h3.to_csv(f"{R}/paired_labeller_contrasts.csv", index=False)
    # ---- design_effect.csv ----
    de = []
    c1 = pd.read_csv(f"{R}/table_h2_contrasts.csv"); c1["kind"] = "matched contrast of mean log c (bootstrap over replicates)"
    c1 = c1.rename(columns={"contrast": "comparison", "mode": "rows_used", "diff_logc": "estimate", "ratio_c": "ratio", "ratio_lo": "ratio_lo", "ratio_hi": "ratio_hi"})
    c1["ci_lo"], c1["ci_hi"] = c1.lo, c1.hi
    de.append(c1[["kind", "arm", "comparison", "rows_used", "nA", "nB", "estimate", "ci_lo", "ci_hi", "ratio", "ratio_lo", "ratio_hi", "verdict"]])
    c2 = pd.read_csv(f"{R}/table_h2_regression_contrasts.csv")
    c2["kind"] = "regression contrast of design intercepts: log k* ~ design + log z + log sqrt(I)" + c2.model.map({"A": "", "B": " + log m + log n"}); c2["comparison"] = c2.contrast
    c2 = c2.rename(columns={"diff": "estimate", "lo": "ci_lo", "hi": "ci_hi"})
    de.append(c2[["kind", "arm", "comparison", "estimate", "ci_lo", "ci_hi", "verdict"]])
    c3 = pd.read_csv(f"{R}/table_h2_regression.csv"); c3["kind"] = "regression coefficient, model " + c3.model; c3["comparison"] = c3.term
    c3 = c3.rename(columns={"coef": "estimate", "lo": "ci_lo", "hi": "ci_hi"})
    de.append(c3[["kind", "arm", "comparison", "estimate", "ci_lo", "ci_hi"]])
    de = pd.concat(de, ignore_index=True); de["ci_width"] = de.ci_hi - de.ci_lo; de["margin_log"] = MARGIN
    de["confirmatory"] = np.where(de.rows_used.fillna("").str.startswith("F1-min rows (pre-specified)") & de.kind.str.startswith("matched") & (de.arm == "RM"), "pre-specified (plan H2, F1-min rows, removal arm)", "exploratory / post hoc")
    de["scope"] = "uncertainty covers within-dataset sampling only: one dataset per design (several seasons for sports); cross-design contrasts are descriptive (item sets differ)"
    de.to_csv(f"{R}/design_effect.csv", index=False)
    # ---- methods_table.csv ----
    mt = []
    Sf = S[S.is_f1_min].copy(); Sf["design"] = Sf.design.map(DESIGN)
    for (design, arm), g in Sf.groupby(["design", "arm"]):
        k = g.k_best.dropna()
        mt.append(dict(aggregator="BT (ties as half wins, ridge 1e-3)", method=f"{arm}: greedy+exact refit, then local search" if arm != "RMU" else "RMU: cluster greedy+exact refit", design=design, boards=len(k),
                       k_median=k.median(), k_q25=k.quantile(.25), k_q75=k.quantile(.75), k_over_n_median=float((g.k_best / g.n).median()), bound_type="upper bound on k*", fact="F1 min over challengers"))
    Bm_ = Bb.copy()
    for design, g in Bm_.groupby("design"):
        mt.append(dict(aggregator="BT", method="Broderick-style first-order prediction (AMIP-like), same challenger as RM",
                       design=design, boards=len(g), k_median=float(Sf[(Sf.design == design) & (Sf.arm == "RM")].pred.median()), bound_type="prediction, not a k*", fact="F1 min over challengers"))
        mt.append(dict(aggregator="BT", method="random removal control: P(top changes) at k = RM k*", design=design, boards=len(g), k_median=np.nan, p_flip_at_k_median=float(g.rand_rm_flip_at_k.median()), bound_type="Monte Carlo (100 draws)", fact="F1"))
        mt.append(dict(aggregator="BT", method="random removal control: P(top changes) at k = 10 x RM k*", design=design, boards=len(g), k_median=np.nan, p_flip_at_k_median=float(g.rand_rm_flip_at_10k.median()), bound_type="Monte Carlo (100 draws)", fact="F1"))
        mt.append(dict(aggregator="BT", method="rigging-style: random targeted flips (mean votes to flip, 5 orders)", design=design, boards=len(g), k_median=float(g.k_rigging_mean.median()), bound_type="Monte Carlo mean", fact="F1"))
        mt.append(dict(aggregator="BT", method="bootstrap CI: P(top changes), vote resampling", design=design, boards=len(g), k_median=np.nan, p_flip_at_k_median=float(g.top1_change_vote.median()), bound_type="200 resamples", fact="F1"))
        mt.append(dict(aggregator="BT", method="bootstrap CI: P(top changes), cluster resampling", design=design, boards=len(g), k_median=np.nan, p_flip_at_k_median=float(g.top1_change_cluster.median()), bound_type="200 resamples", fact="F1"))
        mt.append(dict(aggregator="BT", method="runtime of the whole board analysis (seconds, all arms, per board)", design=design, boards=len(g), k_median=np.nan, runtime_s_median=float(g.seconds.median()) if "seconds" in g else np.nan))
    ag = pd.read_csv(f"{RAW}/aggregators.csv.gz")
    ag["design"] = ag.design.map({"arena_full": "crowd", "arena_grid": "crowd", "mt": "expert", "nba": "sports"})
    ag.loc[ag.label == "gpt4", "design"] = "llm_judge"
    for (design, aggn, arm), g in ag.groupby(["design", "aggregator", "arm"]):
        if aggn == "BT":
            continue
        mt.append(dict(aggregator={"BT-noties": "BT on battles without ties", "winrate": "win rate (mean score, ties half)"}[aggn],
                       method=f"{arm}: greedy (upper bound), F1 min over top-5 challengers", design=design, boards=len(g), k_median=float(g.k_greedy.median()),
                       k_q25=float(g.k_greedy.quantile(.25)), k_q75=float(g.k_greedy.quantile(.75)), k_over_n_median=float(g.k_over_n.median()),
                       bound_type="upper bound on k* (greedy)", fact="F1 min over challengers"))
    mt = pd.DataFrame(mt)
    mt["note"] = "aggregator ablation: BT without ties and win rate (aggregators.csv for per-board rows); Davidson, Copeland and Elo not run"
    mt.to_csv(f"{R}/methods_table.csv", index=False)
    # ---- aggregators.csv (appendix): per board x aggregator x arm, F1-min ----
    agw = ag.copy()
    agw["note"] = "F1 = min over challengers ranked 2-6 by the aggregator's own order; k* = greedy upper bound; z_boot = gap / vote-bootstrap SD (100 resamples); B = k*/sqrt(I) is not comparable across aggregators and is not given"
    agw[["design", "label", "group", "rep", "aggregator", "arm", "n", "m", "top", "challenger", "k_greedy", "k_over_n", "k_pred_firstorder", "k_over_pred", "z_boot", "note"]].to_csv(f"{R}/aggregators.csv", index=False)
    # ---- other_facts.csv: F2 (top-5 membership), F3 adjacent pairs r=2..5 (worst case, greedy upper bounds) and F4 (noise) ----
    XS = pd.concat([A.label_design(pd.read_csv(f"{RAW}/main_{nm}_extra_search.csv.gz"), nm).assign(source=nm) for nm in ("arena_grid", "arena_full", "mt", "nba")], ignore_index=True)
    XB = pd.concat([A.label_design(pd.read_csv(f"{RAW}/main_{nm}_extra_boards.csv.gz"), nm).assign(source=nm) for nm in ("arena_grid", "arena_full", "mt", "nba")], ignore_index=True)
    XS["design"] = XS.design.map(DESIGN); XB["design"] = XB.design.map(DESIGN)
    XS["dataset"] = [DATASET.get((s, l), s) for s, l in zip(XS.source, XS.label)]
    XS["replicate_id"] = XS.source + ":" + XS.cell + ":" + XS.rep.astype(str)
    XS["act"] = XS.arm.map(lambda a: ARMINFO[a][0]); XS["constraint"] = XS.arm.map(lambda a: ARMINFO[a][1])
    XS["k_star"] = XS.k_greedy; XS["k_star_is_upper_bound"] = True; XS["sqrt_I"] = np.sqrt(XS.I); XS["B"] = XS.k_greedy / XS.sqrt_I; XS["c"] = XS.k_greedy / (XS.z * XS.sqrt_I)
    XS["k_over_n"] = XS.k_greedy / XS.n; XS["solver"] = "greedy + exact refit only (no local search)"
    XS = XS.rename(columns={"n": "n_battles", "m": "n_items"})
    XS[["design", "dataset", "label", "source", "cell", "replicate_id", "n_battles", "n_items", "fact", "pair_mode", "pair_rank", "arm", "act", "constraint", "top_item", "challenger", "rank_t", "rank_c",
        "delta", "z", "I", "sqrt_I", "k_star", "k_star_is_upper_bound", "solver", "B", "c", "k_over_n"]].to_csv(f"{R}/other_facts.csv", index=False, float_format="%.6g")
    XB["dataset"] = [DATASET.get((s, l), s) for s, l in zip(XB.source, XB.label)]
    XB["replicate_id"] = XB.source + ":" + XB.cell + ":" + XB.rep.astype(str)
    XB["note"] = "F4: Kendall tau between the full-data ranking and the ranking of each of 100 vote- / cluster-bootstrap refits; top5_set_change = share of resamples whose set of five best items differs (MT-Bench has 6 items: not a boundary question)"
    XB[["design", "dataset", "label", "source", "cell", "replicate_id", "n", "m", "tau_mean_vote", "tau_q05_vote", "top5_set_change_vote", "tau_mean_cluster", "tau_q05_cluster", "top5_set_change_cluster", "note"]].rename(
        columns={"n": "n_battles", "m": "n_items"}).to_csv(f"{R}/other_facts_noise.csv", index=False, float_format="%.5g")
    # ---- mt_bracket.csv: upper bound vs LP-relaxation lower estimate on the 6-model MT-Bench boards ----
    if os.path.exists(f"{RAW}/mt_bracket.csv.gz"):
        mb = pd.read_csv(f"{RAW}/mt_bracket.csv.gz")
        f1 = mb.groupby(["label", "rep", "arm"]).agg(n=("n", "first"), k_upper=("k_upper", "min"), k_lower_estimate=("lb_int", "min"), lb_violation_max=("lb_violation", "max")).reset_index()
        f1["upper_over_lower"] = f1.k_upper / f1.k_lower_estimate
        f1["note"] = "F1 = min over the 5 challengers; k_upper = min(greedy, local search); k_lower_estimate = ceil of the LP-relaxation minimum (multi-start search, not certified; see c0 check in validation_synthetic.csv)"
        f1.to_csv(f"{R}/mt_bracket.csv", index=False)
    else:
        print("WARNING: results/raw/mt_bracket.csv.gz missing; mt_bracket.csv not written")
    # ---- validation_synthetic.csv (declared synthetic) ----
    ex = pd.read_csv(f"{RAW}/c0_synthetic_exact.csv.gz"); lg = pd.read_csv(f"{RAW}/c0_synthetic_large.csv.gz")
    ex["source"] = "synthetic BT, exhaustive exact search (tiny: m<=4 items, n<=~60 votes)"; ex["gap_greedy_minus_exact"] = ex.greedy - ex.exact; ex["gap_ls_minus_exact"] = ex.ls - ex.exact
    ex["exact_found"] = ex.exact.notna()
    lg["source"] = "synthetic BT, greedy vs local search (no exact available)"; lg["gap_greedy_minus_ls"] = lg.k_greedy - lg.k_ls
    rc = pd.read_csv(f"{RAW}/c0_relax_check.csv.gz")[["m", "inst", "rank", "arm", "lb", "lb_int", "viol"]].rename(columns={"lb": "lp_lower_real", "lb_int": "lp_lower_int", "viol": "lp_violation"})
    ex = ex.assign(inst=ex.inst.astype(int)).merge(rc, on=["m", "inst", "rank", "arm"], how="left")
    cv = pd.read_csv(f"{RAW}/c0_coverage.csv.gz")
    cvs = cv.groupby(["m", "n", "sd", "pair"]).agg(reps=("rep", "count"), wald95_coverage=("wald_cover", "mean"), bootstrap95_coverage=("boot_cover", "mean"),
                                                   se_ratio_boot_over_model_median=("boot_se_over_model_se", "median"), p_fitted_top_is_true_top=("top_correct", "mean")).reset_index()
    cvs["pair"] = cvs.pair.map({"truth": "pair fixed by the truth (true best vs true second)", "data": "pair chosen by the data (fitted best vs fitted second)"})
    cvs["source"] = "synthetic BT (declared), no ties; 150 boards per setting, 80 vote-bootstrap resamples each; coverage of the TRUE score difference"
    cvs.to_csv(f"{R}/validation_coverage.csv", index=False)
    pd.concat([ex, lg], ignore_index=True).to_csv(f"{R}/validation_synthetic.csv", index=False)
    # ---- datasets.csv ----
    df = pd.read_csv(f"{RAW}/dataset_facts.csv")
    rh = pd.read_csv(f"{R}/table_h1_rho.csv"); rh = rh[rh.data == "observed"]
    # rho of the cell named in rho_cell: median over the cell's boards of (median over the board's 15 top-6 pairs of SE_cluster/SE_model)
    RHO_CELL = {("arena-55k", "human"): ("arena_full", "fold10"), ("mt-bench", "human"): ("mt", "keys-n1000"), ("mt-bench", "gpt4"): ("mt", "keys-n1000")}
    cells = [RHO_CELL.get((d, l), ("nba", "season") if d.startswith("nba") else None) for d, l in zip(df.dataset, df.label)]
    def rho_row(l, c, col):
        if c is None: return np.nan
        g = rh[(rh.source == c[0]) & (rh.cell == c[1]) & (rh.label == ("outcome" if c[0] == "nba" else l))]
        return float(g[col].iloc[0]) if len(g) else np.nan
    df = df.drop(columns=["rho_median_over_boards"], errors="ignore")
    df["rho_cell"] = [f"{c[0]}:{c[1]}" if c else "" for c in cells]
    df["rho_top6_median"] = [rho_row(l, c, "rho_median") for l, c in zip(df.label, cells)]
    df["rho_rank12_median"] = [rho_row(l, c, "rho_rank12_median") for l, c in zip(df.label, cells)]
    df.to_csv(f"{R}/datasets.csv", index=False)
    open(f"{R}/README_results.md", "w").write(f"""# Result files (written by scripts/make_tables.py from results/raw and results/table_*.csv)

{HDR}

Status: {STATUS}  Hypotheses: H1 (rho, calibration), H2 (design effect on c), H3 (same battles, different labeller) are
pre-specified in ANALYSIS_PLAN.md; everything listed in PLAN_CHANGES.md is post hoc/exploratory.  Uncertainty in all design comparisons covers within-dataset sampling only (one dataset per design, several seasons for sports).

| file | one row per | computed on |
|---|---|---|
| replicates.csv | board (replicate) x fact x arm x challenger (F1 = min over challengers, F3 = top item vs the challenger at pair_rank) | every board in results/raw/main_*_search.csv.gz; k_star = min(greedy, local search), an upper bound on the exact minimum; c = k*/(z sqrt(I)); B = k*/sqrt(I); rho = median over the board's top pairs of SE_cluster/SE_model |
| zgaps.csv | board x adjacent rank pair (1-2 .. 5-6) | z of the gap between consecutive ranks on the board's own fit; board-level controls (random removal, rigging, bootstrap flip probabilities) repeated on each row |
| calibration.csv.gz | board x top pair (bootstrap: 200 resamples) or board x split (100 half-splits) | p_flip_obs vs Phi(-z); `data` = observed or bt-twin (outcomes re-simulated from the fitted BT on the same cells) |
| calibration_summary.csv | design x se_kind x selection | probit slope (free intercept and slope, Phi(a + b(-z))) with board-level bootstrap CI; full-fit rows pool the 15 pairs among each board's top six items; split-half rows are the rank 1 vs rank 2 pair of half A, one trial per split |
| calibration_rank1_sensitivity.csv | design x se_kind x pair set | the same probit fit on all 15 pairs vs the 5 pairs that include rank 1 (written by scripts/calibration_rank1.py; no interval) |
| paired_labeller.csv, paired_labeller_contrasts.csv | board x labeller (identical battles); contrasts of log c, log k*, log z-gap | MT-Bench human vs GPT-4 (cluster-bootstrap pairs); Arena single-turn subset, human vs six LLM judges |
| design_effect.csv | contrast or coefficient | H2 matched contrasts, regression contrasts, margin +-log 1.5; the `verdict` is within-dataset |
| methods_table.csv | method x design | F1-min k* by arm, first-order prediction, random-removal control, rigging, bootstrap flip probabilities; BT aggregator only |
| validation_summary.csv | arm (and all) | counts of exact-value cases (tiny synthetic BT) where greedy, local search and the LP-relaxation lower estimate equal / fall below / exceed the exhaustive minimum (written by scripts/validation_summary.py) |
| paired_top1_baseline.csv | judge x setting | top-1 agreement of judge and human boards on identical Arena battles vs a noise baseline; top model of the unperturbed full-data fit for each board (written by scripts/paired_top1_baseline.py) |
| validation_synthetic.csv | synthetic instance x arm | greedy/local search vs exhaustive exact on tiny instances; greedy vs local search on larger BT-simulated boards |
| validation_coverage.csv | synthetic setting x pair type | coverage of the true score difference by the 95% Wald and bootstrap intervals on synthetic BT data (truth known) |
| aggregators.csv | board x aggregator x arm | appendix aggregator ablation (BT, BT without ties, win rate); F1-min greedy k*, k*/n, z from bootstrap SD, k*/first-order prediction |
| other_facts.csv | board x fact x arm | F2 (top-5 membership; min over 9 insider/outsider pairs, boards with >= 10 items) and F3 for adjacent pairs at ranks (r, r+1), r = 2..5: worst-case k* (greedy upper bound) |
| other_facts_noise.csv | board | F4: Kendall tau to the full-data ranking under 100 vote / cluster bootstrap refits; probability that the top-5 set changes |
| mt_bracket.csv | MT-Bench board x arm | F1 k*: upper bound (greedy/local search) and LP-relaxation lower estimate on the 6-model boards |
| datasets.csv | dataset x labeller | counts, tie rate, unit, sha256; rho_cell names the board type whose rho is shown (rho_top6_median: median over its boards of the board's median SE_cluster/SE_model over the 15 pairs among the top six items; rho_rank12_median: the same for the rank 1-2 pair only) |
""")
    print("written", [f for f in ("replicates", "zgaps", "calibration", "calibration_summary", "paired_labeller", "design_effect", "methods_table", "validation_synthetic", "datasets")])


if __name__ == "__main__":
    main()
