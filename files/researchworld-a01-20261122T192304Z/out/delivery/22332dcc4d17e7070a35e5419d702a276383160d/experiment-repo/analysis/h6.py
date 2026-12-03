"""H6 (exploratory: not one of the pre-specified tests): does a compensability profile predict the sign of the median-vs-mean price difference?
usage: h6.py TABLES_DIR [NBOOT]   reads price.csv; writes h6_profile.csv, h6_outcome.csv, h6_identity.csv, h6_eval.csv, h6_verdict.csv, h6_sign_by_B.csv into TABLES_DIR.

Per target t (own incumbent mode: t must beat every other model under the rule), board score matrix S in points:
  i   = the mean-rule leader among the other models (the rival that fixes the mean price);  a = #{j: t_j >= i_j};  L = sum (t_j - i_j)+;  D = sum (i_j - t_j)+.
  mean depth (uncapped, linear) = D - L = m * (aggregate gap).
  median ("pair" profile, as in the exploratory plan): r = ceil(m/2), shortfalls (i_j - t_j)+, q_pair = sum of the (r-a)+ smallest shortfalls among tasks below i.
  median ("level" profile, Prop. 1): v = largest median among the other models, a_lvl = #{j: t_j >= v}, shortfalls (v - t_j)+, q_lvl = sum of the (r-a_lvl)+ smallest.
  plurality: a = target's task wins, r = (largest win count among the others) + 1, shortfalls to the best other model on each task not won, q = sum of the (r-a)+ smallest.
  Copeland:  a = Copeland score of t, r = (largest Copeland score among the others) + 1; no depth analogue (q undefined).
Outcome y = 1 if the rule X in {median, plurality, copeland} has the larger price than the mean (depth at per-task cap B, or B*), targets already first under X or the mean excluded,
ties (relative difference < 1e-9) dropped.  Predictor: logistic on (a/r, L/D), standardised on the training board, L2 (C=1); baselines: gap only ((D-L)/m), majority class of the training board.
Evaluation: fit on one board, test on another (6 ordered pairs), and leave-one-board-out (fit on the other two pooled).  CIs: bootstrap that resamples the training and the test targets by cluster
(family, mean incumbent; union over schemes with >= MIN_CLUSTERS clusters, as stats.cluster_ci), refitting each time."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.stats import rankdata
from lbprice import boards as BD, rules as R
from stats import MIN_CLUSTERS

T = sys.argv[1]; NB = int(sys.argv[2]) if len(sys.argv) > 2 else int(os.environ.get("NBOOT", 2000))
BOARDS = {"helm_mmlu": lambda: BD.load_helm(), "ollb_bench": lambda: BD.load_ollb("m6"), "ollb_sub": lambda: BD.load_ollb("m39")}
RULES = ["median", "plurality", "copeland"]
BS = [2.0, 5.0, 10.0, 20.0, 100.0]          # 100 = ceilings only (the uncapped reference); 10 is the primary budget of the paper
PRIMARY_B = 10.0
TOL_ABS = 0.05                               # identity match: |solver depth - formula| <= 0.05 points (the solver adds a margin of ~1e-6 per task)


def small_sum(sh, k):
    """sum of the k smallest positive shortfalls (k may be <= 0 -> 0, or exceed the number of shortfalls -> inf)."""
    k = int(k)
    if k <= 0: return 0.0
    s = np.sort(sh[sh > 0])
    return float(s[:k].sum()) if k <= len(s) else np.inf


def profile(board, S, targets, names):
    N, m = S.shape
    mean = S.mean(axis=1); med = np.median(S, axis=1)
    pl = R.plurality_scores(S); cp = R.copeland_cached(S)
    r_med = int(np.ceil(m / 2))
    rows = []
    for t in targets:
        oth = np.delete(np.arange(N), t)
        i = oth[np.argmax(mean[oth])]; v = med[oth].max()
        d = S[t] - S[i]; a = int((d >= 0).sum()); L = float(np.clip(d, 0, None).sum()); D = float(np.clip(-d, 0, None).sum())
        # rule-specific
        a_lvl = int((S[t] >= v).sum()); q_lvl = small_sum(np.clip(v - S[t], 0, None), r_med - a_lvl)
        q_pair = small_sum(np.clip(-d, 0, None), r_med - a)
        # plurality: best other model on each task
        best_oth = np.max(np.delete(S, t, axis=0), axis=0)
        a_pl = float(pl[t]); r_pl = float(pl[oth].max() + 1.0); q_pl = small_sum(np.clip(best_oth - S[t], 0, None), np.ceil(r_pl - a_pl))
        a_cp = float(cp[t]); r_cp = float(cp[oth].max() + 1.0)
        # uncapped-formula minimum caps B*: mean = smallest B with sum_j min(B, headroom_j) >= D - L; median = the (r - a_lvl)-th smallest shortfall to the rival level
        need = D - L; h = np.sort(100.0 - S[t])
        if need <= 0: bstar_mean = 0.0
        elif h.sum() < need: bstar_mean = np.inf
        else:
            bstar_mean = np.inf; cum = np.concatenate([[0.0], np.cumsum(h)])
            for k in range(m):   # tasks 0..k-1 saturate at their headroom, the other m-k are at B
                B_ = (need - cum[k]) / (m - k)
                if (h[k - 1] if k else 0.0) - 1e-12 <= B_ <= h[k] + 1e-12: bstar_mean = B_; break
        sh = np.sort(np.clip(v - S[t], 0, None)[S[t] < v]); kreq = r_med - a_lvl
        bstar_med = 0.0 if kreq <= 0 else (float(sh[kreq - 1]) if kreq <= len(sh) else np.inf)
        rows.append(dict(board=board, target=int(t), model=names[t], m=m, mean_leader=int(i), a_pair=a, L=L, D=D, a_lvl=a_lvl, r_med=r_med, v_median_rival=float(v),
                         q_pair=q_pair, q_lvl=q_lvl, mean_identity=D - L, a_pl=a_pl, r_pl=r_pl, q_pl=q_pl, a_cp=a_cp, r_cp=r_cp, mean_gap=(D - L) / m, bstar_mean_formula=bstar_mean, bstar_median_formula=bstar_med))
    return pd.DataFrame(rows)


def build():
    p = pd.read_csv(f"{T}/price.csv"); p = p[p.incumbent == "own"]
    prof, outs = [], []
    for board, mk in BOARDS.items():
        b = mk(); S = b["S"]; pb = p[p.board == board]
        targets = sorted(pb.target.unique())
        assert [b["names"][t] for t in targets] == [pb[pb.target == t].model.iloc[0] for t in targets], "board rows do not match price.csv"
        pr = profile(board, S, targets, b["names"])
        fam = pb[pb.rule == "mean"].drop_duplicates("target").set_index("target")[["family", "incumbent_id", "init_rank"]]
        pr = pr.join(fam, on="target"); prof.append(pr)
    prof = pd.concat(prof, ignore_index=True)
    # outcomes
    rows = []
    for (board, tgt), g in p.groupby(["board", "target"]):
        pass
    key = ["board", "target"]
    piv = {}
    for col in ("depth_star", "feasible", "B_star", "k_star"):
        piv[col] = p.pivot_table(index=key + ["B"], columns="rule", values=col, aggfunc="first")
    for B in BS:
        for X in RULES:
            dm = piv["depth_star"].xs(B, level="B"); fe = piv["feasible"].xs(B, level="B")
            o = pd.DataFrame(dict(depth_mean=dm["mean"], depth_X=dm[X], feas_mean=fe["mean"].astype(bool), feas_X=fe[X].astype(bool)))
            o["B"] = B; o["rule"] = X; o["metric"] = "depth"; rows.append(o.reset_index())
    bs = p[p.B == 100.0].pivot_table(index=key, columns="rule", values="B_star", aggfunc="first")
    for X in RULES:
        o = pd.DataFrame(dict(depth_mean=bs["mean"], depth_X=bs[X], feas_mean=np.isfinite(bs["mean"]), feas_X=np.isfinite(bs[X])))
        o["B"] = np.nan; o["rule"] = X; o["metric"] = "B_star"; rows.append(o.reset_index())
    out = pd.concat(rows, ignore_index=True)
    return prof, out, p


def identity_check(prof, p):
    """How often the uncapped identities (mean depth = D-L, median depth = q) equal the solver's output at each B."""
    rows = []
    piv = p.pivot_table(index=["board", "target", "B"], columns="rule", values="depth_star", aggfunc="first")
    fea = p.pivot_table(index=["board", "target", "B"], columns="rule", values="feasible", aggfunc="first")
    for B in BS:
        for board, g in prof.groupby("board"):
            idx = pd.MultiIndex.from_arrays([g.board, g.target, [B] * len(g)])
            dpt = piv.reindex(idx); fe = fea.reindex(idx)
            dpt.index = g.index; fe.index = g.index
            for rule, formula, lab in (("mean", g.mean_identity, "D-L"), ("median", g.q_lvl, "q (level)"), ("median", g.q_pair, "q (pair)"), ("plurality", g.q_pl, "q (plurality, approx.)")):
                sol = dpt[rule]; ok = fe[rule].astype(bool) & (sol > 0) & np.isfinite(formula)
                inf_f = fe[rule].astype(bool) & (sol > 0) & ~np.isfinite(formula)
                diff = (sol - formula)[ok]
                match = (diff.abs() <= TOL_ABS)
                below = (diff < -TOL_ABS).mean() if ok.sum() else np.nan   # solver cheaper than the formula
                above = (diff > TOL_ABS).mean() if ok.sum() else np.nan
                rows.append(dict(board=board, m=int(g.m.iloc[0]), rule=rule, formula=lab, B=B, n_targets=len(g), n_feasible_not_first=int(ok.sum()), n_feasible_formula_inf=int(inf_f.sum()),
                                 n_infeasible=int((~fe[rule].astype(bool)).sum()), share_match=float(match.mean()) if ok.sum() else np.nan,
                                 share_solver_below=below, share_solver_above=above,
                                 median_abs_diff=float(diff.abs().median()) if ok.sum() else np.nan, max_abs_diff=float(diff.abs().max()) if ok.sum() else np.nan,
                                 formula_exact=bool(rule != 'plurality' and not (rule == 'median' and int(g.m.iloc[0]) % 2 == 0)), exact_solver=bool(p[(p.board == board) & (p.rule == rule)].solver.eq("exact").all())))
    # minimum caps B*: formula against the solver's bisection (tolerance 0.01 points)
    bs = p[p.B == 100.0].pivot_table(index=["board", "target"], columns="rule", values="B_star", aggfunc="first")
    for board, g in prof.groupby("board"):
        sol = bs.reindex(pd.MultiIndex.from_arrays([g.board, g.target])); sol.index = g.index
        for rule, formula, lab in (("mean", g.bstar_mean_formula, "B* mean (headroom spread)"), ("median", g.bstar_median_formula, "B* median (level)")):
            x = sol[rule]; ok = np.isfinite(x) & (x > 0) & np.isfinite(formula)
            diff = (x - formula)[ok]
            rows.append(dict(board=board, m=int(g.m.iloc[0]), rule=rule, formula=lab, B=np.nan, n_targets=len(g), n_feasible_not_first=int(ok.sum()), n_feasible_formula_inf=int((np.isfinite(x) & (x > 0) & ~np.isfinite(formula)).sum()),
                             n_infeasible=int((~np.isfinite(x)).sum()), share_match=float((diff.abs() <= 0.02).mean()) if ok.sum() else np.nan,
                             share_solver_below=float((diff < -0.02).mean()) if ok.sum() else np.nan, share_solver_above=float((diff > 0.02).mean()) if ok.sum() else np.nan,
                             median_abs_diff=float(diff.abs().median()) if ok.sum() else np.nan, max_abs_diff=float(diff.abs().max()) if ok.sum() else np.nan,
                             formula_exact=not (rule == "median" and int(g.m.iloc[0]) % 2 == 0), exact_solver=True))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------------------------- model
def fit_logit(X, y, C=1.0, iters=40):
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-12] = 1.0
    Z = np.c_[np.ones(len(X)), (X - mu) / sd]
    w = np.zeros(Z.shape[1]); reg = np.eye(Z.shape[1]) / C; reg[0, 0] = 0
    for _ in range(iters):
        pr = 1 / (1 + np.exp(-np.clip(Z @ w, -30, 30)))
        g = Z.T @ (pr - y) + reg @ w
        H = (Z * (pr * (1 - pr))[:, None]).T @ Z + reg + 1e-9 * np.eye(len(w))
        step = np.linalg.solve(H, g); w = w - step
        if np.abs(step).max() < 1e-8: break
    return mu, sd, w


def predict(model, X):
    mu, sd, w = model
    return np.c_[np.ones(len(X)), (X - mu) / sd] @ w


def auc(y, s):
    y = np.asarray(y); n1 = int(y.sum()); n0 = len(y) - n1
    if n1 == 0 or n0 == 0: return np.nan
    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def acc(y, s, thr=0.0):
    return float(((s > thr).astype(int) == y).mean())


def cluster_labels(d):
    return [pd.factorize(d.family)[0], pd.factorize(d.incumbent_id)[0]]


def boot_eval(tr, te, feats, nboot, rng_seed):
    """AUC/accuracy of three predictors (profile, gap only, majority) with a cluster bootstrap that resamples train and test clusters (union over schemes)."""
    def one(trd, ted):
        res = {}
        ytr = trd.y.values; yte = ted.y.values
        if ytr.min() == ytr.max() or yte.min() == yte.max(): return None
        for name, cols in feats.items():
            mod = fit_logit(trd[cols].values, ytr)
            s = predict(mod, ted[cols].values)
            res["auc_" + name] = auc(yte, s); res["acc_" + name] = acc(yte, s)
        maj = int(ytr.mean() >= 0.5)
        res["auc_majority"] = 0.5; res["acc_majority"] = float((yte == maj).mean())
        return res
    est = one(tr, te)
    if est is None: return None
    out = {k: dict(est=v, los=[], his=[]) for k, v in est.items()}
    rng = np.random.default_rng(rng_seed)
    ncl = []
    for sch in (0, 1):
        ltr = cluster_labels(tr)[sch]; lte = cluster_labels(te)[sch]
        ktr, kte = ltr.max() + 1, lte.max() + 1
        if min(ktr, kte) < MIN_CLUSTERS: continue
        ncl.append(min(ktr, kte))
        gtr = [np.flatnonzero(ltr == c) for c in range(ktr)]; gte = [np.flatnonzero(lte == c) for c in range(kte)]
        vals = {k: [] for k in est}
        for _ in range(nboot):
            a = tr.iloc[np.concatenate([gtr[c] for c in rng.integers(0, ktr, ktr)])]
            b = te.iloc[np.concatenate([gte[c] for c in rng.integers(0, kte, kte)])]
            r = one(a, b)
            if r is None: continue
            for k in est: vals[k].append(r[k])
        for k in est:
            v = np.array(vals[k], float)
            if len(v) >= 50:
                out[k]["los"].append(np.nanpercentile(v, 2.5)); out[k]["his"].append(np.nanpercentile(v, 97.5))
    res = {}
    for k, o in out.items():
        res[k] = o["est"]; res[k + "_lo"] = min(o["los"]) if o["los"] else np.nan; res[k + "_hi"] = max(o["his"]) if o["his"] else np.nan
    res["n_clusters_min"] = min(ncl) if ncl else 0
    return res


def dataset(prof, out, X, metric, B, variant):
    o = out[(out.rule == X) & (out.metric == metric) & ((out.B == B) if metric == "depth" else True)].copy()
    d = prof.merge(o, on=["board", "target"])
    if variant == "both_feasible":
        d = d[d.feas_mean & d.feas_X]
    else:  # infeasible counts as +inf; defined when at least one is feasible
        d = d[d.feas_mean | d.feas_X]
        d["depth_mean"] = np.where(d.feas_mean, d.depth_mean, np.inf); d["depth_X"] = np.where(d.feas_X, d.depth_X, np.inf)
    d = d[(d.depth_mean > 0) & (d.depth_X > 0)]          # targets already first under either rule are excluded
    with np.errstate(invalid="ignore"):
        tie = (d.depth_X == d.depth_mean) | (np.abs(np.log(d.depth_X / d.depth_mean)) < 1e-9)
    d = d[~tie].copy()
    d["y"] = (d.depth_X > d.depth_mean).astype(int)
    # features
    if X == "median": a, r = d.a_pair, d.r_med; alvl = d.a_lvl
    elif X == "plurality": a, r = d.a_pl, d.r_pl; alvl = a
    else: a, r = d.a_cp, d.r_cp; alvl = a
    d["x_a"] = a / r; d["x_a_lvl"] = alvl / r; d["x_LD"] = d.L / d.D; d["x_gap"] = np.log(d.mean_gap)
    d["x_gap_raw"] = d.mean_gap
    return d


FEATS = {"profile": ["x_a", "x_LD"], "gap": ["x_gap"]}
FEATS_LVL = {"profile": ["x_a_lvl", "x_LD"], "gap": ["x_gap"]}


def verdict_word(rows):
    ev = [r for r in rows if r is not None]
    if not ev: return "not computable"
    if all(r["auc_profile"] >= 0.8 and r["auc_profile_lo"] > 0.6 for r in ev): return "supported"
    if any(r["auc_profile_lo"] > 0.5 for r in ev): return "partial"
    return "failed"


def main():
    prof, out, p = build()
    prof.to_csv(f"{T}/h6_profile.csv", index=False)
    idt = identity_check(prof, p); idt.to_csv(f"{T}/h6_identity.csv", index=False)
    out.drop(columns=[c for c in out.columns if c.startswith("k_")], errors="ignore").to_csv(f"{T}/h6_outcome.csv", index=False)
    # sign by B
    sb = []
    for B in BS:
        for X in RULES:
            for var in ("both_feasible", "inf_if_infeasible"):
                for board in BOARDS:
                    d = dataset(prof, out, X, "depth", B, var); d = d[d.board == board]
                    sb.append(dict(rule=X, B=B, variant=var, board=board, n=len(d), share_X_dearer=float(d.y.mean()) if len(d) else np.nan, n_dearer=int(d.y.sum()), n_cheaper=int((1 - d.y).sum())))
    for X in RULES:
        d = dataset(prof, out, X, "B_star", np.nan, "inf_if_infeasible")
        for board in BOARDS:
            g = d[d.board == board]; sb.append(dict(rule=X, B=np.nan, variant="B_star", board=board, n=len(g), share_X_dearer=float(g.y.mean()) if len(g) else np.nan, n_dearer=int(g.y.sum()), n_cheaper=int((1 - g.y).sum())))
    pd.DataFrame(sb).to_csv(f"{T}/h6_sign_by_B.csv", index=False)
    # evaluation
    ev, bl = [], list(BOARDS)
    cells = [(X, "depth", B, var) for X in RULES for B in BS for var in ("both_feasible", "inf_if_infeasible")] + [(X, "B_star", np.nan, "inf_if_infeasible") for X in RULES]
    for ci, (X, metric, B, var) in enumerate(cells):
        d = dataset(prof, out, X, metric, B, var)
        # level variant needs different feature column for the median; run both feature sets for the median
        for featname, feats in (("pair", FEATS), ("level", FEATS_LVL)):
            if featname == "level" and X != "median": continue
            for scheme in ("pair", "lobo"):
                for te_b in bl:
                    trains = [[b] for b in bl if b != te_b] if scheme == "pair" else [[b for b in bl if b != te_b]]
                    for trb in trains:
                        tr = d[d.board.isin(trb)]; te = d[d.board == te_b]
                        base = dict(rule=X, metric=metric, B=B, variant=var, features=featname, scheme=scheme, train="+".join(trb), test=te_b, n_train=len(tr), n_test=len(te),
                                    train_share_dearer=float(tr.y.mean()) if len(tr) else np.nan, test_share_dearer=float(te.y.mean()) if len(te) else np.nan)
                        if len(tr) < 20 or len(te) < 20 or tr.y.nunique() < 2 or te.y.nunique() < 2 or tr.y.value_counts().min() < 5 or te.y.value_counts().min() < 5:
                            ev.append(dict(base, evaluable=False)); continue
                        r = boot_eval(tr.reset_index(drop=True), te.reset_index(drop=True), feats, NB, 1000 + ci)
                        # identity classifier (no fit): D-L - q is positive when the median-type rule is cheaper -> score for "X dearer" = q - (D-L)
                        if X == "median" and metric == "B_star":
                            sc = (te.bstar_median_formula - te.bstar_mean_formula).replace([np.inf, -np.inf], 1e9).fillna(0)
                            r["auc_identity"] = auc(te.y.values, sc.values); r["acc_identity"] = float(((sc > 0).astype(int) == te.y).mean())
                        elif X == "median":
                            qcol = "q_lvl" if featname == "level" else "q_pair"
                            sc = (te[qcol] - te.mean_identity).replace(np.inf, 1e9)
                            r["auc_identity"] = auc(te.y.values, sc.values); r["acc_identity"] = float(((sc > 0).astype(int) == te.y).mean())
                        elif X == "plurality":
                            sc = (te.q_pl - te.mean_identity).replace(np.inf, 1e9)
                            r["auc_identity"] = auc(te.y.values, sc.values); r["acc_identity"] = float(((sc > 0).astype(int) == te.y).mean())
                        ev.append(dict(base, evaluable=r is not None, **(r or {})))
        print("cell", ci + 1, "of", len(cells), flush=True)
    ev = pd.DataFrame(ev); ev.to_csv(f"{T}/h6_eval.csv", index=False)
    # verdict per cell: pairs scheme (fit on one board, tested on another), by feature definition
    vr = []
    for (X, metric, B, var, fn), g in ev[ev.scheme == "pair"].groupby(["rule", "metric", "B", "variant", "features"], dropna=False):
        rows = [r for r in g[g.evaluable == True].to_dict("records")]
        gl = ev[(ev.scheme == "lobo") & (ev.features == fn) & (ev.rule == X) & (ev.metric == metric) & (ev.variant == var) & ((ev.B == B) if metric == "depth" else True) & (ev.evaluable == True)]
        vr.append(dict(rule=X, metric=metric, B=B, variant=var, features=fn, n_pairs_evaluable=len(rows), boards_evaluable=",".join(sorted(set(r["test"] for r in rows))), verdict_pairs=verdict_word(rows),
                       min_auc_profile=min([r["auc_profile"] for r in rows], default=np.nan), min_auc_lo=min([r["auc_profile_lo"] for r in rows], default=np.nan),
                       max_auc_gap=max([r["auc_gap"] for r in rows], default=np.nan), verdict_lobo=verdict_word(gl.to_dict("records")), n_lobo_evaluable=len(gl),
                       min_auc_profile_lobo=gl.auc_profile.min() if len(gl) else np.nan, min_auc_lo_lobo=gl.auc_profile_lo.min() if len(gl) else np.nan))
    pd.DataFrame(vr).to_csv(f"{T}/h6_verdict.csv", index=False)
    print(pd.DataFrame(vr).to_string())


if __name__ == "__main__":
    main()
