"""Tidy result tables for the figures and tables of the paper -> results/tables/*.csv  (column meanings: results/tables/README.md).
Reads only files under results/ (and the raw data for datasets.csv).  Run from the repository root after the board scripts."""
import glob, json, os, subprocess, sys
sys.path.insert(0, "code")
import numpy as np, pandas as pd
from scipy.stats import norm

OUT = "results/tables"
os.makedirs(OUT, exist_ok=True)
DESIGN = {"Arena55k": "crowd votes (human)", "Arena-judge": "LLM judge verdicts on Arena battles", "MT-Bench": "MT-Bench (expert human / GPT-4)",
          "NBA": "sports results", "ArenaM30": "crowd votes (human), 30-model chunk", "ArenaB5": "crowd votes (human), 1/5 of a half"}
DEP = {"Arena55k": "prompt", "Arena-judge": "prompt", "MT-Bench": "question", "NBA": "calendar month", "ArenaM30": "prompt", "ArenaB5": "prompt"}
PERT = (("rem", "removal"), ("flip", "flip"))


def long(df, split, kind):
    rows = []
    for mode, name in PERT:
        d = pd.DataFrame(dict(
            dataset=df.dataset, design=df.dataset.map(DESIGN), variant=df.get("variant", "season"), board=df.board, split=split, kind=kind,
            family=df.family, r=df.r, a=df.a, b=df.b, perturbation=name, N_board_votes=df.N, N_ab=df.n_ab, M=df.M,
            tie_rate=df.tie_rate, votes_per_pair=df.votes_per_pair, gap=df.delta,
            kstar_refit=df[f"k_best_{mode}"], kstar_s2=df[f"k_s2_{mode}"], kstar_s3=df.get(f"k_s3_{mode}", np.nan),
            kstar_amip=df[f"k1_{mode}"], kstar_first_frac=df[f"kfrac_{mode}"], witness_valid=df[f"k_s2_valid_{mode}"],
            z_arena=df.z_naive, z_cluster=df.z_cluster, sd_arena=df.sd_naive, sd_cluster=df.sd_cluster, N_eff=df[f"neff_{mode}"],
            tau_first=df[f"tau_naive_{mode}"], tau_cluster=df[f"tau_cluster_{mode}"], tau_ij=df[f"tau_ij_{mode}"], tau_refit=df[f"tau_refit_{mode}"],
            reversal_freq_naive=1 - df.p_keep_naive, phi_neg_z=norm.cdf(-df.z_naive),
            null_reverse_frac=df.get(f"null_reverse_frac_{mode}", np.nan), null_delta_med=df.get(f"null_delta_med_{mode}", np.nan),
            agrees=df.get("agrees", np.nan)))
        rows.append(d)
    out = pd.concat(rows, ignore_index=True)
    out["kstar_over_Nab"] = out.kstar_refit / out.N_ab
    out["kstar_over_N"] = out.kstar_refit / out.N_board_votes
    out["cap_votes"] = out.N_board_votes                   # search cap: the greedy may change up to all votes of the board
    out["censored"] = ~np.isfinite(out.kstar_refit)
    return out


def with_cis(rm):
    """Attach bootstrap percentile CIs: first-order budget (rank-defined replicate conclusions, from the *_rep.npz) and the
    refit-verified greedy witness (results/witness_ci_*.csv, same resampling)."""
    for c in ("k1_lo", "k1_hi", "kstar_lo", "kstar_hi", "log_tau_ij_lo", "log_tau_ij_hi"):
        rm[c] = np.nan
    for f in glob.glob("results/main_*_rep.npz"):
        z = np.load(f)
        for lab in sorted({k.split("__")[0] for k in z.files}):
            for mode, name, tk in (("k_rem", "removal", "tau_ij_rem"), ("k_flip", "flip", "tau_ij_flip")):
                K = z[f"{lab}__{mode}"]; T = z[f"{lab}__{tk}"]
                for r in range(K.shape[1]):
                    m = (rm.board == lab) & (rm.r == r + 1) & (rm.perturbation == name) & (rm.variant.isin(["human", "gpt4_all", "human_matched", "gpt4_matched", "human_sub"]) | rm.variant.str.startswith("judge_") & ~rm.variant.str.endswith("humanpairs"))
                    lo, hi = np.nanpercentile(K[:, r], [2.5, 97.5]); tl, th = np.nanpercentile(np.log(T[:, r]), [2.5, 97.5])
                    rm.loc[m, ["k1_lo", "k1_hi", "log_tau_ij_lo", "log_tau_ij_hi"]] = [lo, hi, tl, th]
    for f in glob.glob("results/witness_ci_*.csv"):
        w = pd.read_csv(f); w = w[w.valid & np.isfinite(w.k_s2)]
        for (lab, r, pert), g in w.groupby(["board", "r", "perturbation"]):
            m = (rm.board == lab) & (rm.r == r) & (rm.perturbation == ("removal" if pert == "remove" else "flip")) & rm.variant.isin(["human", "gpt4_all"])
            lo, hi = np.percentile(g.k_s2, [2.5, 97.5])
            rm.loc[m, ["kstar_lo", "kstar_hi"]] = [lo, hi]
    return rm


def main():
    mains = []
    for f in sorted(glob.glob("results/main_*.csv")):
        mains.append(long(pd.read_csv(f), "full data", "main"))
    for sp in ("pilot", "test"):
        d = pd.read_csv(f"results/q3_{sp}_boards.csv")
        d["variant"] = d.dataset
        mains.append(long(d, sp, "replicate_board"))
    rm = with_cis(pd.concat(mains, ignore_index=True))
    rm.to_csv(f"{OUT}/results_main.csv", index=False)

    # ---- validity
    v = []
    mb = rm[rm.kind == "main"]
    v.append(pd.DataFrame(dict(source="real board", dataset=mb.dataset, board=mb.board, variant=mb.variant, conclusion_r=mb.r, perturbation=mb.perturbation,
        k_amip_predicted=mb.kstar_amip, k_first_frac=mb.kstar_first_frac, k_refit_verified=mb.kstar_refit, k_greedy=mb.kstar_s2, k_stronger_search=mb.kstar_s3,
        k_exact=np.nan, instance_size=mb.N_board_votes, witness_valid=mb.witness_valid)))
    q0 = [dict(r, source_file=f) for f in glob.glob("results/q0_exact_*.json") for r in json.load(open(f))]
    if q0:
        q = pd.DataFrame(q0)
        v.append(pd.DataFrame(dict(source="real small instance (random vote subsample)", dataset=q.src.map({"arena": "Arena55k", "mtbench": "MT-Bench"}), board="subsample",
            variant="human", conclusion_r=q["rank"] + 1, perturbation=q["mode"].map({"remove": "removal", "flip": "flip"}), k_amip_predicted=q.k1, k_first_frac=np.nan,
            k_refit_verified=np.minimum(q.k2, q.k3), k_greedy=q.k2, k_stronger_search=q.k3, k_exact=q.exact, instance_size=q.N, witness_valid=q.witness_valid)))
    sy = [r for f in glob.glob("results/q0_synth_a_*.json") for r in json.load(open(f)) if r.get("ok")]
    if sy:
        q = pd.DataFrame(sy)
        v.append(pd.DataFrame(dict(source="SYNTHETIC board (never a study result)", dataset="synthetic", board="synthetic", variant="S-a", conclusion_r=q["rank"] + 1,
            perturbation=q["mode"].map({"remove": "removal", "flip": "flip"}), k_amip_predicted=q.k1, k_first_frac=np.nan, k_refit_verified=np.minimum(q.k2, q.k3),
            k_greedy=q.k2, k_stronger_search=q.k3, k_exact=q.exact, instance_size=q.N, witness_valid=q.witness_valid)))
    pd.concat(v, ignore_index=True).to_csv(f"{OUT}/validity.csv", index=False)

    # ---- replicates: board replicates (NBA seasons, Arena chunks) and bootstrap draws
    rb = rm[rm.kind == "replicate_board"]
    rp = [pd.DataFrame(dict(dataset=rb.dataset, replicate_kind="board (NBA season / Arena chunk)", replicate_id=rb.board, split=rb.split, conclusion_r=rb.r,
          perturbation=rb.perturbation, log_tau=np.log(rb.tau_first), log_tau_refit=np.log(rb.tau_refit.where(rb.tau_refit > 0)), log_tau_cluster=np.log(rb.tau_cluster.where(rb.tau_cluster > 0)),
          log_kstar=np.log(rb.kstar_refit.where(rb.kstar_refit > 0)), z_arena=rb.z_arena, N=rb.N_board_votes))]
    for f in glob.glob("results/main_*_rep.npz"):
        z = np.load(f)
        for lab in sorted({k.split("__")[0] for k in z.files}):
            for mode, name, tk, nk in (("k_rem", "removal", "tau_ij_rem", "neff_rem"), ("k_flip", "flip", "tau_ij_flip", "neff_flip")):
                T = z[f"{lab}__{tk}"]; K = z[f"{lab}__{mode}"]
                B_, R_ = T.shape
                rp.append(pd.DataFrame(dict(dataset=rm[rm.board == lab].dataset.iloc[0], replicate_kind="bootstrap draw (naive; conclusion = rank r of the draw)",
                    replicate_id=[f"{lab}#{i}" for i in np.repeat(np.arange(B_), R_)], split="full data", conclusion_r=np.tile(np.arange(1, R_ + 1), B_), perturbation=name,
                    log_tau=np.log(T.ravel()), log_tau_refit=np.nan, log_tau_cluster=np.nan, log_kstar=np.log(K.ravel()), z_arena=np.nan, N=np.nan)))
    pd.concat(rp, ignore_index=True).to_csv(f"{OUT}/replicates.csv", index=False)

    # ---- bootstrap sd
    sd = rm[(rm.perturbation == "removal")][["dataset", "board", "variant", "split", "kind", "r", "gap", "sd_arena", "sd_cluster"]].copy()
    sd["cluster_unit"] = sd.dataset.map(DEP)
    sd.rename(columns={"r": "conclusion_r", "sd_arena": "sd_arena_style", "sd_cluster": "sd_cluster_bootstrap"}).to_csv(f"{OUT}/bootstrap_sd.csv", index=False)

    # ---- board summary and the design test
    nb = rm[(rm.kind == "replicate_board") & (rm.perturbation == "removal") & np.isfinite(rm.tau_first) & (rm.tau_first > 0)]
    bs = nb.groupby(["dataset", "board", "split"]).apply(lambda g: pd.Series(dict(
        n_conclusions=len(g), mean_log_tau=np.log(g.tau_first).mean(), mean_log_tau_cluster=np.log(g.tau_cluster).mean(),
        mean_log_tau_refit=np.log(g.tau_refit.where(g.tau_refit > 0)).mean(), mean_log_tau_ij=np.log(g.tau_ij).mean(),
        mean_log_z=np.log(g.z_arena.abs()).mean(), mean_half_log_neff=0.5 * np.log(g.N_eff).mean(), N=g.N_board_votes.iloc[0], M=g.M.iloc[0],
        tie_rate=g.tie_rate.iloc[0], votes_per_pair=g.votes_per_pair.iloc[0])), include_groups=False).reset_index()
    bs.to_csv(f"{OUT}/board_summary.csv", index=False)
    margin = json.load(open("results/margin.json"))["margin"]
    try:
        commit = subprocess.check_output(["git", "log", "--diff-filter=A", "--format=%H %cI", "--", "results/margin.json"], text=True).split("\n")[-2]
    except Exception:
        commit = "unknown"
    q3 = json.load(open("results/q3_test.json"))
    lab = {"lt": "log tau, removal, naive-bootstrap z (PRE-REGISTERED PRIMARY)", "lt_flip": "log tau, flip (sensitivity)", "lt_refit": "log tau_refit, removal (sensitivity)", "lt_cluster": "log tau, removal, cluster-bootstrap z (sensitivity)"}
    dt = pd.DataFrame([dict(contrast=r["contrast"], outcome=lab[r["col"]], primary=r["col"] == "lt", n_boards_a=r["n_a"], n_boards_b=r["n_b"], coefficient=r["est"], ci_lo=r["lo"], ci_hi=r["hi"],
                            equivalence_margin=r["margin"], margin_recorded_in_commit=commit, verdict=r["verdict"],
                            reason="95% percentile bootstrap over boards (10,000 resamples within dataset); margin inside/outside decides the verdict") for r in q3])
    mt = mtbench_contrast(bs, margin)
    pd.concat([dt, mt], ignore_index=True).to_csv(f"{OUT}/design_test.csv", index=False)
    # exploratory: dataset coefficient with covariates (board level, test boards)
    tb = bs[(bs.split == "test") & bs.dataset.isin(["ArenaM30", "NBA"])]
    X = np.column_stack([np.ones(len(tb)), (tb.dataset == "ArenaM30").astype(float), np.log(tb.votes_per_pair), tb.tie_rate, tb.mean_log_z])
    rng = np.random.default_rng(11)
    est = np.linalg.lstsq(X, tb.mean_log_tau.values, rcond=None)[0]
    bsr = []
    for _ in range(2000):
        i = np.concatenate([rng.choice(np.where(tb.dataset == d)[0], (tb.dataset == d).sum()) for d in ("ArenaM30", "NBA")])
        bsr.append(np.linalg.lstsq(X[i], tb.mean_log_tau.values[i], rcond=None)[0])
    lo, hi = np.percentile(bsr, [2.5, 97.5], axis=0)
    pd.DataFrame(dict(term=["intercept", "ArenaM30 (vs NBA)", "log votes per pair", "tie rate", "mean log z"], coef=est, lo=lo, hi=hi,
                      note="EXPLORATORY OLS of board-level mean log tau (primary) on covariates, test boards; ArenaM30 and NBA only; not pre-registered")).to_csv(f"{OUT}/covariate_adjustment.csv", index=False)

    paired_tables()
    datasets_table(rm)
    q5 = [pd.read_csv(f) for f in sorted(glob.glob("results/q5_*.csv"))]
    if q5:
        pd.concat(q5, ignore_index=True).to_csv(f"{OUT}/aggregators.csv", index=False)
    pd.concat([pd.read_csv(f) for f in sorted(glob.glob("results/tier2_add_*.csv"))], ignore_index=True).to_csv(f"{OUT}/additions.csv", index=False)


def mtbench_contrast(bs, margin):
    """MT-Bench (one board, 6 models) against Arena M30 test boards on log tau_IJ: MT-Bench uncertainty from its bootstrap draws, Arena from board resampling."""
    z = np.load("results/main_mtbench_rep.npz")
    T = np.log(z["mtbench_human__tau_ij_rem"])[:, :5]
    draws = np.nanmean(T, axis=1)
    mt = pd.read_csv("results/main_mtbench.csv"); mt = mt[mt.variant == "human"]
    pt = np.log(mt.tau_ij_rem).mean()
    ar = bs[(bs.split == "test") & (bs.dataset == "ArenaM30")].mean_log_tau_ij.values
    rng = np.random.default_rng(5)
    d = np.array([rng.choice(draws) - rng.choice(ar, len(ar)).mean() for _ in range(10000)])
    lo, hi = np.percentile(d, [2.5, 97.5])
    est = pt - ar.mean()
    v = "no difference at this margin" if (-margin < lo and hi < margin) else ("differs" if (lo > 0 or hi < 0) else "undecided at this sample")
    return pd.DataFrame([dict(contrast="MT-Bench (human, F2 r<=5) - ArenaM30 (test boards)", outcome="log tau_IJ, removal (SD_IJ-based z; NOT the primary quantity; MT-Bench is one board, interval from question-level bootstrap draws)",
                              primary=False, n_boards_a=1, n_boards_b=len(ar), coefficient=est, ci_lo=lo, ci_hi=hi, equivalence_margin=margin, margin_recorded_in_commit="see above",
                              verdict=v, reason="MT-Bench draws: 300 naive-bootstrap replicates (conclusion = rank r of the draw); Arena: bootstrap over boards; margin from the replicate spread of the other designs is applied as is")])


def paired_tables():
    files = sorted(glob.glob("results/paired_*.csv*"))
    if not files:
        return
    p = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
    terms = ["log_k", "log_z", "half_log_neff", "log_tau"]
    full = p[p.rep == -1]
    boot = p[p.rep >= 0]
    keys = ["dataset", "unit", "r", "perturbation"]
    rows = []
    for k, g in full.groupby(keys):
        h = g[g.side == "human"].iloc[0]; j = g[g.side == "judge"].iloc[0]
        b = boot[(boot.dataset == k[0]) & (boot.unit == k[1]) & (boot.r == k[2]) & (boot.perturbation == k[3])]
        bh = b[b.side == "human"].set_index("rep"); bj = b[b.side == "judge"].set_index("rep")
        row = dict(dataset=k[0], judge_or_pair=k[1], conclusion_r=k[2], perturbation=k[3], gap_human=h.gap, gap_judge=j.gap, n_boot=len(bh))
        for t in terms:
            d = (bj[t] - bh[t]).dropna()
            row.update({f"human_{t}": h[t], f"judge_{t}": j[t], f"delta_{t}": j[t] - h[t], f"delta_{t}_lo": d.quantile(.025), f"delta_{t}_hi": d.quantile(.975)})
        rows.append(row)
    pr = pd.DataFrame(rows)
    # orientation: does the judge order the pair as the human does (gap sign in the full sample)?  recorded in results_main (`agrees`) for judge_*_humanpairs
    ag = pd.read_csv(f"{OUT}/results_main.csv")
    ag = ag[ag.variant.str.endswith("humanpairs")][["variant", "r", "perturbation", "agrees"]]
    ag["judge_or_pair"] = ag.variant.str.replace("^judge_", "", regex=True).str.replace("_humanpairs", "")
    ag = ag.drop_duplicates(["judge_or_pair", "r"])[["judge_or_pair", "r", "agrees"]].rename(columns={"r": "conclusion_r", "agrees": "judge_orders_pair_as_human"})
    pr = pr.merge(ag, on=["judge_or_pair", "conclusion_r"], how="left")
    pr.to_csv(f"{OUT}/paired.csv", index=False)
    # summary over judges (replicates) : conclusions where the judge orders the pair as the human does; mean of the paired differences over r, then median/range over judges
    ok = pr[(pr.judge_orders_pair_as_human != False)]
    per = ok.groupby(["dataset", "judge_or_pair", "perturbation"])[[f"delta_{t}" for t in terms]].mean().reset_index()
    sm = per.groupby(["dataset", "perturbation"])[[f"delta_{t}" for t in terms]].agg(["median", "min", "max", "count"])
    sm.columns = ["_".join(c) for c in sm.columns]
    sm.reset_index().to_csv(f"{OUT}/paired_summary.csv", index=False)
    dis = pr.groupby(["dataset", "judge_or_pair"]).judge_orders_pair_as_human.apply(lambda x: int((x == False).sum() // 2)).reset_index(name="n_conclusions_judge_disagrees")
    dis.to_csv(f"{OUT}/paired_disagreements.csv", index=False)


def datasets_table(rm):
    import data
    rows = []
    df, names, ix, y = data.arena55k()
    bd = data.arena_board(df, names, ix, y)
    rows.append(dict(dataset="Arena-55k", design="crowd pairwise votes (human, pairwise, pre-filtered)", votes=int(bd.N), models=bd.M, votes_per_pair=bd.N / bd.P, tie_rate=bd.n[1::3].sum() / bd.N,
                     dependence_unit="prompt", unique_clusters=int(bd.clusters.shape[0]), version="HF lmarena-ai/arena-human-preference-55k @18c298340948", games="",
                     confounded_with="crowd, open prompts, 64 models, tie option, two-sided order"))
    h = data.mtbench("human"); g = data.mtbench("gpt4")
    names2 = sorted(set(h.model_a) | set(h.model_b))
    for lab, d in (("MT-Bench human (expert)", h), ("MT-Bench GPT-4 judge", g)):
        b = data.mtbench_board(d, names2, lab)
        rows.append(dict(dataset=lab, design="80 questions x 2 turns, 6 models, " + ("expert votes" if "human" in lab else "GPT-4 verdicts on all pairs"), votes=int(b.N), models=b.M,
                         votes_per_pair=b.N / b.P, tie_rate=b.n[1::3].sum() / b.N, dependence_unit="question", unique_clusters=int(b.clusters.shape[0]),
                         version="HF lmsys/mt_bench_human_judgments @f7d2896d2cc5", games="", confounded_with="one board with 6 models, curated questions"))
    jb = rm[(rm.dataset == "Arena-judge") & (rm.perturbation == "removal") & (rm.r == 1) & ~rm.variant.str.endswith("humanpairs")]
    rows.append(dict(dataset="Arena-55k judged by 17 LLM judges", design="LLM-judge verdicts (argmax of order-averaged probabilities) on the same battles", votes=(f"{int(jb.N_board_votes.min())} per judge (joined by id)" if jb.N_board_votes.min() == jb.N_board_votes.max() else f"{int(jb.N_board_votes.min())}-{int(jb.N_board_votes.max())} per judge (joined by id)"),
                     models=64, votes_per_pair="", tie_rate=f"{jb.tie_rate.min():.3f}-{jb.tie_rate.max():.3f}", dependence_unit="prompt", unique_clusters="", version="HF potsawee/chatbot-arena-llm-judges @638a7e3be3078e55 (no licence stated)",
                     games="", confounded_with="paired with Arena-55k humans on identical battles"))
    nb = data.nba_seasons()
    allg = sum(b.N for b in nb.values())
    rows.append(dict(dataset="NBA 1947-2015 (regular seasons)", design="game results, one board per season, home-advantage BT", votes=int(allg), models="~12-30 teams per season", votes_per_pair="per unordered pair, seasons 1950/1980/2015: " + "; ".join(f"{nb[k].N / len({tuple(np.sort(np.where(d[:nb[k].M] != 0)[0])) for d in nb[k].D}):.1f}" for k in (1950, 1980, 2015)),
                     tie_rate=0.0, dependence_unit="calendar month", unique_clusters="", version="fivethirtyeight/data nba-elo @4c1ff5e3aef1", games=f"{int(allg)} games ({len(nb)} seasons; _iscopy==0 rows)",
                     confounded_with="no ties, home advantage, season-long schedules, deterministic outcomes by team strength"))
    pd.DataFrame(rows).to_csv(f"{OUT}/datasets.csv", index=False)


if __name__ == "__main__":
    main()
