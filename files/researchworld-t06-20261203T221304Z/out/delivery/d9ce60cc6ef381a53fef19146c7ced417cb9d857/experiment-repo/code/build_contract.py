"""Assemble the delivered per-case tables (results/contract/*.csv, schema in results/README.md) from the raw per-claim runs in results/.
usage: build_contract.py [part ...]   parts: datasets claims kstar noise linearity controls guide hypotheses (default: all)
Nothing is computed here that a run script did not produce, except descriptive transforms (kappa, tau, joint-claim minima, contrasts, leave-group-out regressions)."""
import glob, os, sys, json
import numpy as np, pandas as pd
import analysis_load as L

RES = "/hutian/repo/results"; OUT = f"{RES}/contract"; SEED = 20261204
os.makedirs(OUT, exist_ok=True)
FORM = "bt_half_win"          # logistic BT-MLE, ties = half-wins, position (Arena, MT-Bench) / home-court (NBA) covariate, ridge 1e-4
ACT = {"remove": "removal", "flip_swap": "flip_AB", "flip_tie2win": "flip_tie_to_win", "flip_win2tie": "flip_win_to_tie", "flip_pooled": "flip_pooled"}
SRC = {"arena55k": "crowd", "mtbench_human": "expert", "mtbench_gpt4": "llm_judge"}


def save(df, name):
    """delivered table: parquet (zstd; committed) and csv (local convenience copy, git-ignored: the repository's LFS rule limits csv volume)."""
    df = df.copy()
    for c in df.columns:
        if df[c].dtype == object:
            nn = df[c].dropna()
            df[c] = df[c].astype("boolean") if len(nn) and all(isinstance(v, (bool, np.bool_)) for v in nn) else df[c].map(lambda v: v if pd.isna(v) else str(v)).astype("string")
    df.to_parquet(f"{OUT}/{name}.parquet", compression="zstd", index=False); df.to_csv(f"{OUT}/{name}.csv", index=False)


def design_name(ds): return "sports" if ds.startswith("nba") else SRC[ds]
def cid(ds, i, j): return f"{ds}|{i}>{j}"


def base():
    d = L.load()
    d["claim_id"] = [cid(a, b, c) for a, b, c in zip(d.dataset, d.i, d.j)]
    d["design_class"] = d.dataset.map(design_name)
    return d


def dataset_table():
    from lbstab import data
    rows = []
    d = base(); d = d[(d.unit == "vote") & (d.family == "remove")]
    specs = [("arena55k", lambda: data.arena55k(), "lmarena-ai/arena-human-preference-55k @18c29834", "vote (identical-prompt cluster)"),
             ("mtbench_human", lambda: data.mtbench("human"), "lmsys/mt_bench_human_judgments @f7d2896d (human)", "vote (question cluster)"),
             ("mtbench_gpt4", lambda: data.mtbench("gpt4"), "lmsys/mt_bench_human_judgments @f7d2896d (gpt4_pair)", "vote (question cluster)")]
    specs += [(f"nba_{y}", (lambda y=y: data.nba_season(y)), "fivethirtyeight/data nba-elo @4c1ff5e3 (nbaallelo.csv, regular season)", "vote (game); no cluster unit") for y in data.nba_seasons() if y <= 2015]
    for ds, f, src, unit in specs:
        V = f(); P = V.P
        pairs = {(min(a, b), max(a, b)) for a, b in zip(V.i, V.j)}
        x = d[(d.dataset == ds)]; xs = x[x.z_vote >= 2]
        rows.append(dict(dataset=ds, design=design_name(ds), source=src, N=V.N, players=P, tie_rate=float(np.mean(V.y == 0.5)),
                         graph_density=len(pairs) / (P * (P - 1) / 2), unit=unit, n_pair_claims=len(x), n_claims_z_ge_2=len(xs),
                         Neff_model_min=xs.Neff_model.min() if len(xs) else np.nan, Neff_model_median=xs.Neff_model.median() if len(xs) else np.nan,
                         Neff_model_max=xs.Neff_model.max() if len(xs) else np.nan, rho_vote_median=xs.rho_vote.median() if len(xs) else np.nan,
                         n_clusters=int(V.cluster.max() + 1) if V.cluster is not None else np.nan, model_form=FORM, seed=SEED))
    t = pd.DataFrame(rows); save(t, "datasets"); return t


def claims_table(d, ds_tab):
    tie = ds_tab.set_index("dataset").tie_rate; dens = ds_tab.set_index("dataset").graph_density; P = ds_tab.set_index("dataset").players
    r = d[d.family == "remove"]
    rows = []
    for unit in ("vote", "cluster"):
        x = r[r.unit == unit]
        if unit == "vote":
            z, se, neff_s = x.z_vote, x.se_vote, x.Neff_vote
        else:
            z, se, neff_s = x.z_cluster, x.se_cluster, x.Neff_cluster
        rows.append(pd.DataFrame(dict(claim_id=x.claim_id, claim_type="pair", dataset=x.dataset, design=x.design_class, unit=unit, model_form=FORM, seed=SEED,
                                      i=x.i, j=x.j, rank_i=x.rank_i, rank_j=x.rank_j, gap=x.gap, z=z, SE=se, SE_model=x.se_model, N=x.N, n_ij=x.n_ij,
                                      n_i_plus_n_j=x.n_i + x.n_j, n_touch=x.n_touch, N_eff=x.Neff_model, N_eff_sandwich=neff_s,
                                      rho=se / x.se_model, tie_rate=x.dataset.map(tie), graph_density=x.dataset.map(dens), players=x.dataset.map(P))))
    c = pd.concat(rows, ignore_index=True)
    return c


def joint_claims(d, fam, ds_tab):
    """Top-1 and top-K set claims (K = 3, 5): 'the top-K set is above the rest' is reversed as soon as ONE boundary pair (r <= K < s) is reversed, so the
    verified budget of the joint claim is the minimum over its boundary pairs of the pair budgets (upper bound); its z is the minimum boundary z
    (the weakest link = the max-t statistic of the one-sided reversal). Boundary pairs are the claims in the per-pair tables (all pairs of the dataset)."""
    rows = []
    x = d[(d.unit == "vote") & (d.family == fam)]
    for ds, g in x.groupby("dataset"):
        for K in (1, 3, 5):
            b = g[(g.rank_i < K) & (g.rank_j >= K)]
            if b.rank_j.nunique() < 1 or len(b) == 0: continue
            if len(b) != K * (g.rank_j.max() + 1 - K): continue            # incomplete pair table: skip
            if b.k_best.isna().any(): kb = np.nan
            else: kb = b.k_best.min()
            w = b.loc[b.z_vote.idxmin()]
            rows.append(dict(claim_id=f"{ds}|top{K}", claim_type="top1" if K == 1 else "topk", K=K, dataset=ds, design=w.design_class, unit="vote", model_form=FORM, seed=SEED,
                             action=ACT[fam], z=b.z_vote.min(), N=w.N, n_boundary_pairs=len(b), boundary_scope="top-12 pairs only (rest of the league not in the claim table)" if ds.startswith("nba") else "all pairs of the dataset", weakest_pair=w.claim_id, k_best=kb, k_lin=b.k_lin.min(), N_eff=w.Neff_model,
                             kappa_Neff=kb / (b.z_vote.min() * np.sqrt(w.Neff_model)), tau=kb / (b.z_vote.min() * np.sqrt(w.N))))
    return rows


def boot_intervals():
    fs = glob.glob(f"{RES}/boot/*_vote*.csv")
    b = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    b = b[b.k_best.notna()].copy()
    b["claim_id"] = [cid(a, c, e) for a, c, e in zip(b.dataset, b.i, b.j)]
    b["kappa_Neff"] = b.k_best / (b.z_vote * np.sqrt(b.Neff_model)); b["kappa_N"] = b.k_best / (b.z_vote * np.sqrt(b.N))
    g = b.groupby(["claim_id", "family"])
    q = lambda c, p: g[c].quantile(p)
    out = pd.DataFrame(dict(n_boot=g.size(), k_lo=q("k_best", .025), k_hi=q("k_best", .975), kappa_Neff_lo=q("kappa_Neff", .025), kappa_Neff_hi=q("kappa_Neff", .975),
                            kappa_N_lo=q("kappa_N", .025), kappa_N_hi=q("kappa_N", .975), z_boot_lo=q("z_vote", .025), z_boot_hi=q("z_vote", .975))).reset_index()
    return out[out.n_boot >= 20]


def kstar_table(d, ds_tab):
    h1 = pd.read_csv(f"{RES}/h1_ratio.csv"); h1 = h1[h1["match"] == "z-matched"][["dataset", "i", "j", "family", "tau_PB", "ratio_PB"]]
    ex = pd.concat([pd.read_csv(f) for f in glob.glob(f"{RES}/exact/*.csv")], ignore_index=True)[["dataset", "i", "j", "family", "k_relax", "k_int"]].rename(columns={"k_int": "k_search"})
    bi = boot_intervals()
    x = d.copy()
    x = x.merge(h1, on=["dataset", "i", "j", "family"], how="left").merge(ex, on=["dataset", "i", "j", "family"], how="left")
    x["action"] = x.family.map(ACT)
    x = x.merge(bi.rename(columns={"family": "family"}), on=["claim_id", "family"], how="left")
    zc = np.where(x.unit == "vote", x.z_vote, x.z_cluster)
    vote = x.unit == "vote"
    out = pd.DataFrame(dict(claim_id=x.claim_id, claim_type="pair", dataset=x.dataset, design=x.design_class, unit=x.unit, model_form=FORM, seed=SEED, action=x.action,
                            z=zc, N=x.N, k_oneshot=x.k_oneshot, k_greedy=x.k_greedy, k_exact=x.k_best, k_best=x.k_best, k_lin=x.k_lin, k_search=x.k_search, k_relax=x.k_relax,
                            verified=x.k_best.notna(), censored=x.k_best.isna(), kmax=x.kmax,
                            tau=np.where(vote, x.k_best / (zc * np.sqrt(x.N)), x.k_best / (zc * np.sqrt(x.kmax))),   # vote: total N; cluster: number of clusters (kmax of the cluster unit)
                            tau_G=np.where(vote, x.tau_G, np.nan), tau_PB=np.where(vote, x.tau_PB, np.nan), tau_over_PB=np.where(vote, x.ratio_PB, np.nan),
                            kappa_N=np.where(vote, x.k_best / (zc * np.sqrt(x.N)), np.nan),
                            kappa_nij=np.where(vote, x.k_best / (zc * np.sqrt(x.n_ij.clip(lower=1))), np.nan), kappa_ntouch=np.where(vote, x.k_best / (zc * np.sqrt(x.n_touch)), np.nan),
                            kappa_Neff=np.where(vote, x.k_best / (zc * np.sqrt(x.Neff_model)), np.nan),
                            kappa_Neff_sandwich=np.where(vote, x.k_best / (zc * np.sqrt(x.Neff_vote)), np.nan), rho=x.rho_vote, N_eff=x.Neff_model,
                            k_lo=x.k_lo, k_hi=x.k_hi, kappa_Neff_lo=x.kappa_Neff_lo, kappa_Neff_hi=x.kappa_Neff_hi, kappa_N_lo=x.kappa_N_lo, kappa_N_hi=x.kappa_N_hi, n_boot=x.n_boot))
    rows = [out]
    # insertion budgets
    ins = pd.concat([pd.read_csv(f) for f in glob.glob(f"{RES}/insertion/*.csv")], ignore_index=True)
    ins = L.add_model_se(ins); ins = ins[L.connected_flag(ins)].reset_index(drop=True); ins["claim_id"] = [cid(a, b, c) for a, b, c in zip(ins.dataset, ins.i, ins.j)]; ins["design_class"] = ins.dataset.map(design_name)
    for mode in ("boost", "demote"):
        a = pd.DataFrame(dict(claim_id=ins.claim_id, claim_type="pair", dataset=ins.dataset, design=ins.design_class, unit="vote", model_form=FORM, seed=SEED, action="insert_adversary",
                              variant=mode, z=ins.z_vote, N=ins.N, k_best=ins[f"k_ins_adv_{mode}"], k_greedy=ins[f"k_ins_adv_{mode}"], verified=ins[f"k_ins_adv_{mode}"].notna(),
                              n_opponents_used=ins[f"nopp_adv_{mode}"], N_eff=ins.Neff_model, rho=ins.rho_vote))
        p = pd.DataFrame(dict(claim_id=ins.claim_id, claim_type="pair", dataset=ins.dataset, design=ins.design_class, unit="vote", model_form=FORM, seed=SEED, action="insert_platform",
                              variant=mode, z=ins.z_vote, N=ins.N, k_best=ins[f"k_ins_plat_{mode}_med"], k_greedy=ins[f"k_ins_plat_{mode}_min"],
                              verified=ins[f"k_ins_plat_{mode}_med"].notna(), n_censored_draws=ins[f"k_ins_plat_{mode}_cens"], N_eff=ins.Neff_model, rho=ins.rho_vote))
        rows += [a, p]
    for k in rows[1:]:
        k["kappa_Neff"] = k.k_best / (k.z * np.sqrt(k.N_eff)); k["kappa_N"] = k.k_best / (k.z * np.sqrt(k.N)); k["tau"] = k.kappa_N
    # joint claims
    jr = []
    for fam in ("remove", "flip_pooled"): jr += joint_claims(d, fam, ds_tab)
    rows.append(pd.DataFrame(jr))
    pr = []
    for f in glob.glob(f"{RES}/pubrank/*.csv"):
        p = pd.read_csv(f); p["design"] = p.dataset.map(design_name)
        pr.append(pd.DataFrame(dict(claim_id=[f"{a}|published_rank:{m}" for a, m in zip(p.dataset, p.model)], claim_type="published_rank", dataset=p.dataset, design=p.design, unit="vote",
                                    model_form=FORM, seed=SEED, action=p.family.map(ACT), z=p.z_margin, k_oneshot=p.k_oneshot, k_greedy=p.k_greedy, k_best=p.k_best, k_exact=p.k_best, k_lin=p.k_lin,
                                    verified=p.k_best.notna(), rank_point=p.rank_point, rank_published=p.rank_published, rank_published_after=p.rank_published_after,
                                    published_rank_changed=p.published_rank_changed, n_models_status_changed=p.n_models_status_changed, critical_rival=p.j_critical)))
    rows.append(pd.concat(pr, ignore_index=True))
    k = pd.concat(rows, ignore_index=True)
    save(k, "kstar"); return k


def linearity_table(d):
    x = d[d.unit == "vote"].copy()
    x["action"] = x.family.map(ACT)
    out = pd.DataFrame(dict(claim_id=x.claim_id, dataset=x.dataset, design=x.design_class, unit="vote", model_form=FORM, seed=SEED, action=x.action, z=x.z_vote,
                            k_exact=x.k_best, k_lin=x.k_lin, ratio_exact_over_lin=x.k_best / x.k_lin, k_over_Neff=x.k_best / x.Neff_model, k_over_N=x.k_best / x.N,
                            lin_undefined=x.k_lin.isna(), outside_band_1p5=~((x.k_best / x.k_lin >= 1 / 1.5) & (x.k_best / x.k_lin <= 1.5)),
                            separation_flag=np.nan))
    save(out, "linearity"); return out


def noise_table(d):
    fs = glob.glob(f"{RES}/noise/*.csv")
    n = pd.concat([pd.read_csv(f) for f in fs], ignore_index=True)
    n = n[L.connected_flag(n)].reset_index(drop=True)
    n["claim_id"] = [cid(a, b, c) for a, b, c in zip(n.dataset, n.i, n.j)]
    n["design"] = n.dataset.map(design_name); n["unit"] = "vote"; n["model_form"] = FORM; n["seed"] = SEED
    n["sd_over_se"] = n.margin_sd / n.se_vote; n["mean_shift_over_se"] = (n.margin_mean - n.gap) / n.se_vote
    n["margin_over_se"] = n.margin_mean / n.se_vote
    # k_noise_equiv: votes of random removal that move the claim margin by one SE (sd of the margin under random removal of k votes = SE sqrt(k/(N-k)) -> k = N/2);
    # empirical: the largest tested k's sd/SE is in the table, this column is the analytic value (checked against sd_over_se of the rows).
    n["k_noise_equiv"] = np.where(n.action == "rand_removal", n.N / 2, np.nan)
    save(n, "noise"); return n


def guide_cv(d, ds_tab):
    """Leave-group-out prediction of log k* (removal, z >= 2, uncensored) from quantities available WITHOUT running an attack: log z, log N_eff,m,
    tie rate, log players, graph density (no tau, no influence). Groups: each NBA season, Arena, MT human, MT GPT-4. Models are fitted on the other groups.
    Baselines: kappa = const (k = c z sqrt(N_eff)), z-only, N-only, global-median k."""
    from numpy.linalg import lstsq
    x = d[(d.unit == "vote") & (d.family == "remove") & (d.z_vote >= 2) & d.k_best.notna()].copy()
    t = ds_tab.set_index("dataset")
    x["tie"] = x.dataset.map(t.tie_rate); x["lp"] = np.log(x.dataset.map(t.players)); x["dens"] = x.dataset.map(t.graph_density)
    x["lz"] = np.log(x.z_vote); x["lne"] = np.log(x.Neff_model); x["lN"] = np.log(x.N); x["lk"] = np.log(x.k_best)
    x["group"] = x.dataset
    x["wt"] = 1.0
    feats = {"guide": ["lz", "lne", "tie", "lp", "dens"], "z_Neff": ["lz", "lne"], "z_only": ["lz"], "N_only": ["lN"]}
    rows = []
    def fit(tr, cols, off=None):
        X = np.column_stack([np.ones(len(tr))] + [tr[c] for c in cols]); y = tr.lk.values - (0 if off is None else off)
        # ridge 1e-6 for the near-collinear dataset-level covariates
        A_ = X.T @ X + 1e-6 * np.eye(X.shape[1]); return np.linalg.solve(A_, X.T @ y)
    preds = {}
    for g in x.group.unique():
        te = x[x.group == g]; tr = x[x.group != g]
        # one season = one group; training weights: each group counts equally (dataset-level sampling units), so Arena's 1638 claims do not dominate
        w = 1.0 / tr.groupby("group").group.transform("size"); sw = np.sqrt(w.values)
        out = {}
        for name, cols in feats.items():
            Xtr = np.column_stack([np.ones(len(tr))] + [tr[c] for c in cols]) * sw[:, None]
            beta = np.linalg.solve(Xtr.T @ Xtr + 1e-6 * np.eye(Xtr.shape[1]), Xtr.T @ (tr.lk.values * sw))
            out[name] = np.column_stack([np.ones(len(te))] + [te[c] for c in cols]) @ beta
        lkap = float(np.average((tr.lk - tr.lz - 0.5 * tr.lne).values, weights=w.values))
        out["kappa_const"] = te.lz.values + 0.5 * te.lne.values + lkap
        out["global_median_k"] = np.full(len(te), float(np.average(tr.lk, weights=w.values)))
        for k_, v in out.items():
            preds[(g, k_)] = v
        for ci, (idx, r) in enumerate(te.iterrows()):
            rows.append(dict(claim_id=r.claim_id, fold_group=g, design=r.design_class, k_true=r.k_best, z=r.z_vote, N_eff=r.Neff_model,
                             k_pred=float(np.exp(out["guide"][ci])), **{f"baseline_pred_{k_}": float(np.exp(v[ci])) for k_, v in out.items() if k_ != "guide"}))
    t = pd.DataFrame(rows); t["unit"] = "vote"; t["model_form"] = FORM; t["seed"] = SEED
    save(t, "guide_cv")
    # error summary: median |log ratio| per group (group-level units), bootstrap over groups
    rng = np.random.default_rng(SEED)
    summ = []
    names = {"guide": "k_pred", "kappa_const": "baseline_pred_kappa_const", "z_Neff": "baseline_pred_z_Neff", "z_only": "baseline_pred_z_only", "N_only": "baseline_pred_N_only", "global_median_k": "baseline_pred_global_median_k"}
    t["design_group"] = np.where(t.fold_group.str.startswith("nba"), "nba_season", t.fold_group)
    for m, c in names.items():
        t["err_" + m] = np.abs(np.log(t[c] / t.k_true))
    G = t.groupby("fold_group")[[f"err_{m}" for m in names]].median()      # median abs log error per held-out group
    nbaG = G[G.index.str.startswith("nba")]
    for m in names:
        e = nbaG[f"err_{m}"].values
        bs = [np.median(rng.choice(e, len(e))) for _ in range(2000)]
        summ.append(dict(model=m, scope=f"NBA leave-one-season-out ({len(nbaG)} folds: seasons with at least one claim z >= 2)", stat="median over seasons of the median |log(k_pred/k_true)|", value=float(np.median(e)),
                         lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), n_groups=len(e), factor=float(np.exp(np.median(e)))))
        for g in ("arena55k", "mtbench_human", "mtbench_gpt4"):
            summ.append(dict(model=m, scope=f"leave-dataset-out: {g} (one unit; no interval)", stat="median |log(k_pred/k_true)| over its claims", value=float(G.loc[g, f"err_{m}"]),
                             lo=np.nan, hi=np.nan, n_groups=1, factor=float(np.exp(G.loc[g, f"err_{m}"]))))
    # paired comparison: guide minus kappa_const per NBA season (negative = guide better)
    for base_ in ("kappa_const", "z_Neff"):
      dlt = (nbaG["err_guide"] - nbaG[f"err_{base_}"]).values
      bs = [np.median(rng.choice(dlt, len(dlt))) for _ in range(2000)]
      summ.append(dict(model=f"guide - {base_}", scope=f"NBA leave-one-season-out ({len(nbaG)} folds: seasons with at least one claim z >= 2)", stat="median over seasons of the difference in median |log error| (<0: guide better)",
                       value=float(np.median(dlt)), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), n_groups=len(dlt), factor=np.nan))
    save(pd.DataFrame(summ), "guide_cv_summary")
    return t


def main():
    parts = sys.argv[1:] or ["datasets", "claims", "kstar", "noise", "linearity", "controls", "guide"]
    ds_tab = dataset_table() if ("datasets" in parts or set(parts) & {"claims", "guide"}) else None
    d = base()
    if "claims" in parts:
        c = claims_table(d, ds_tab)
        j = pd.DataFrame(joint_claims(d, "remove", ds_tab))
        save(c, "claims"); print("claims", len(c))
    if "kstar" in parts: print("kstar", len(kstar_table(d, ds_tab if ds_tab is not None else pd.read_csv(f"{OUT}/datasets.csv"))))
    if "noise" in parts: print("noise", len(noise_table(d)))
    if "linearity" in parts: print("linearity", len(linearity_table(d)))
    if "guide" in parts: guide_cv(d, ds_tab if ds_tab is not None else pd.read_csv(f"{OUT}/datasets.csv"))
    if "controls" in parts:
        import controls_table; controls_table.build(OUT)


if __name__ == "__main__":
    main()
