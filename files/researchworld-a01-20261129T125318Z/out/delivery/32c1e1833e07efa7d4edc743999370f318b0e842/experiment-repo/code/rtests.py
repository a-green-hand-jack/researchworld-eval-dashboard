"""Pre-registered tests R1-R5 of the Brief, E1/E3 summaries, E4 predictors and E6/E7 tables, from the result files.
   python code/rtests.py            -> results/tables/R*.csv, results/verdicts.md
Targets: top-30 models by the board's mean rule (rank_mean 2..31).  Clusters for every CI: family (organisation); on the Open LLM
Leaderboard the organisation is the fullname prefix, on HELM the first word of the model name.  B = 4000 cluster-bootstrap draws (seed 1)."""
import itertools, pathlib, sys
import numpy as np, pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import invest as I, datasets
from run_grid import rules_for

R = pathlib.Path(__file__).resolve().parent.parent / "results"; T = R / "tables"; T.mkdir(exist_ok=True)
RNG = np.random.default_rng(1); NB = 4000
BOARDS = {   # name -> (grid file, bstar file, dataset loader args)
    "helm57": ("grid_helm57_full.csv", "bstar_helm57_Nall_c0", dict(name="helm57", N=None, clean=False)),
    "ollfine": ("grid_ollfine_N100_full_clean.csv", "bstar_ollfine_N100_c1", dict(name="ollfine", N=100, clean=True)),
    "ollbbh24": ("grid_ollbbh24_N100_full_clean.csv", "bstar_ollbbh24_N100_c1", dict(name="ollbbh24", N=100, clean=True)),
    "oll6raw": ("grid_oll6raw_N100_full_clean.csv", "bstar_oll6raw_N100_c1", dict(name="oll6raw", N=100, clean=True)),
}
MEANF = "mean"; MEDIANT = ["median", "plurality", "copeland"]
CAPB = {0.02: "('rel', 0.02)", 0.05: "('rel', 0.05)", 0.1: "('rel', 0.1)", 0.2: "('rel', 0.2)", 0.4: "('rel', 0.4)"}
R2RULES = ["min", "geo", "mean", "q25", "median", "q75", "borda", "plurality", "copeland"]

def family(name, board):
    return name.split("_")[0] if board != "helm57" else name.split()[0]

def clusterboot(vals, fam, stat=np.mean, nb=NB):
    """cluster bootstrap CI of stat over target-level `vals` (family clusters)."""
    vals = np.asarray(vals, float); fam = np.asarray(fam); ok = ~np.isnan(vals)
    vals, fam = vals[ok], fam[ok]
    if len(vals) == 0: return np.nan, np.nan, np.nan
    u = np.unique(fam); idx = [np.where(fam == f)[0] for f in u]; out = []
    for _ in range(nb):
        pick = RNG.integers(0, len(u), len(u)); out.append(stat(vals[np.concatenate([idx[i] for i in pick])]))
    return stat(vals), *np.quantile(out, [.025, .975])

def load_grid(board):
    g = pd.read_csv(R / BOARDS[board][0]); g["fam"] = [family(t, board) for t in g.target]
    g["k"] = np.where(g.breadth_status == "ok", g.breadth, np.where(g.breadth_status == "infeasible", np.inf, np.nan))
    g["d"] = np.where(g.depth_status == "ok", g.depth, np.where(g.depth_status == "infeasible", np.inf, np.nan)) if "depth" in g else np.nan
    return g

def top(g, K=31): return g[g.rank_mean <= K]

# ------------------------------------------------------------------ R1
def r1(rows):
    for b in BOARDS:
        try: g = top(load_grid(b)); bs = pd.read_csv(R / (BOARDS[b][1] + ".csv"))
        except FileNotFoundError: continue
        bref = np.nanmedian(bs[(bs.rule == MEANF)].Bstar_pts.replace(np.inf, np.nan))
        for B, capname in list(CAPB.items()) + [(None, "('top', 1)")]:
            gg = g[g.cap == capname]
            if gg.empty: continue
            P = gg.pivot_table(index=["target", "fam"], columns="rule", values="k", aggfunc="first").reset_index()
            m = int(gg.m.iloc[0])
            for r in MEDIANT:
                if r not in P or MEANF not in P: continue
                more = (P[r] > P[MEANF]).astype(float); both = np.isfinite(P[r]) & np.isfinite(P[MEANF])
                diff = ((P[r] - P[MEANF]) / m).where(both)
                p, plo, phi = clusterboot(more, P.fam); dm, dlo, dhi = clusterboot(diff, P.fam)
                verdict = ("untestable" if both.sum() < 10 else "supported" if p >= .8 and dlo > 0 else "partial" if p >= .6 and dlo > 0 else "failed")
                rows.append(dict(board=b, m=m, B=B if B else "top1", Bref_mean_pts=bref, at_or_above_Bref=(B is not None and B >= bref),
                                 rule=r, n_targets=len(P), p_more_breadth=p, p_lo=plo, p_hi=phi, p_less=float((P[r] < P[MEANF]).mean()),
                                 feas_rule=float(np.isfinite(P[r]).mean()), feas_mean=float(np.isfinite(P[MEANF]).mean()),
                                 both_feasible=int(both.sum()), diff_frac_mean=dm, diff_lo=dlo, diff_hi=dhi, verdict=verdict))

# ------------------------------------------------------------------ R2 / E3: who is cheapest in depth
def r2(rows):
    for b in BOARDS:
        try: g = top(load_grid(b))
        except FileNotFoundError: continue
        for capname in list(CAPB.values()) + ["('top', 1)"]:
            gg = g[(g.cap == capname) & g.rule.isin(R2RULES)]
            if gg.empty: continue
            D = gg.pivot_table(index="target", columns="rule", values="d", aggfunc="first")
            D = D.replace(0, np.nan)                  # already first under the rule: price 0 (counted separately)
            low = D.min(axis=1); anyfeas = np.isfinite(low)
            for r in D.columns:
                win = ((D[r] <= low + 1e-9) & np.isfinite(D[r]))[anyfeas].mean() if anyfeas.any() else np.nan
                rows.append(dict(board=b, cap=capname, rule=r, share_cheapest_depth=win, share_feasible=float(np.isfinite(D[r]).mean()),
                                 depth_median=float(np.nanmedian(D[r].replace(np.inf, np.nan))) if np.isfinite(D[r]).any() else np.nan, n=int(anyfeas.sum())))

def paired_ratio(rows):
    """log(price_A / price_B) of depth at the top-1 cap and at fixed B, cluster CI, against the mean rule and Borda."""
    for b in BOARDS:
        try: g = top(load_grid(b))
        except FileNotFoundError: continue
        for capname in ["('top', 1)", "('rel', 0.1)", "('rel', 0.2)", "('rel', 0.4)"]:
            P = g[g.cap == capname].pivot_table(index=["target", "fam"], columns="rule", values="d", aggfunc="first").reset_index()
            for a, c in [("median", "mean"), ("plurality", "mean"), ("copeland", "mean"), ("borda", "mean"), ("min", "mean"), ("geo", "mean"), ("plurality", "median")]:
                if a not in P or c not in P: continue
                ok = np.isfinite(P[a]) & np.isfinite(P[c]) & (P[a] > 1e-4) & (P[c] > 1e-4)
                lr = np.log(P[a] / P[c]).where(ok)
                m, lo, hi = clusterboot(lr, P.fam)
                rows.append(dict(board=b, cap=capname, A=a, B=c, n=int(ok.sum()), mean_log_ratio=m, lo=lo, hi=hi, share_A_cheaper=float((P[a] < P[c])[ok].mean()) if ok.any() else np.nan))

# ------------------------------------------------------------------ R3 / E4
def base_features(board, K=31):
    a = BOARDS[board][2]; df = datasets.load(a["name"], a["N"], clean=a["clean"]); X = df.values; n, m = X.shape
    out = {}
    for rname, rule in rules_for(m).items():
        if rname in ("max", "quad", "harmonic", "condorcet"): continue
        ag = I.aggregate(X, rule)
        for t in range(1, K):
            o = np.delete(np.arange(n), t); lead = o[np.argmax(ag[o])]
            d = X[lead] - X[t]
            out[(df.index[t], rname)] = dict(gap=ag[lead] - ag[t], sd_diff=float(np.std(d)), ahead=float((X[t] > X[lead]).mean()),
                                              sd_t=float(np.std(X[t])), head=float((1 - X[t]).mean()), m=m)
    return pd.DataFrame(out).T.reset_index().rename(columns={"level_0": "target", "level_1": "rule"})

def r3(rows, rows_ct, cap="('top', 1)", K=31):
    """Held-out prediction of log (depth / m) from the rule-specific gap (and a profile block), leave-one-board-out.
    depth/m is the cross-granularity unit of the Brief; profile = log sd of (leader - target), share of tasks where the target is
    ahead of the rule's leader, target dispersion, mean headroom; fitted by ridge with the penalty chosen by leave-one-out on the training boards."""
    boards = [b for b in ("helm57", "ollfine", "ollbbh24")]
    data = {}
    for b in boards:
        try: g = load_grid(b)
        except FileNotFoundError: continue
        g = g[(g.cap == cap) & (g.rank_mean <= K)][["target", "rule", "d", "k"]]
        f = base_features(b, K); f = f.merge(g, on=["target", "rule"]); f["board"] = b; data[b] = f
    if len(data) < 2: return
    def prep(f, rule):
        h = f[(f.rule == rule)].copy()
        for c in ("gap", "sd_diff", "ahead", "sd_t", "head", "m", "d"): h[c] = h[c].astype(float)
        h = h[np.isfinite(h.d) & (h.d / h.m > 1e-5) & (h.gap > 1e-9)].copy()
        h["y"] = np.log(h.d / h.m); h["lgap"] = np.log(h.gap); h["lsd"] = np.log(h.sd_diff + 1e-6); return h
    def design(h, feats): return np.column_stack([h[c].values for c in feats])
    def ridge(Xtr, ytr, alpha):
        mu, sd = Xtr.mean(0), Xtr.std(0) + 1e-9; Z = (Xtr - mu) / sd; ym = ytr.mean()
        w = np.linalg.solve(Z.T @ Z + alpha * np.eye(Z.shape[1]), Z.T @ (ytr - ym)); return lambda Xn: ((Xn - mu) / sd) @ w + ym
    def loo_alpha(Xtr, ytr):
        best = None
        for al in (0.01, 0.1, 1, 10, 100):
            err = 0
            for i in range(len(ytr)):
                msk = np.arange(len(ytr)) != i; err += (ridge(Xtr[msk], ytr[msk], al)(Xtr[i:i + 1])[0] - ytr[i]) ** 2
            if best is None or err < best[0]: best = (err, al)
        return best[1]
    def r2s(y, yh): return 1 - ((y - yh) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    rules = sorted(set.intersection(*[set(f.rule) for f in data.values()]))
    for rule in rules:
        sub = {b: prep(f, rule) for b, f in data.items()}
        for te in sub:
            tr = pd.concat([sub[b] for b in sub if b != te]); c = sub[te]
            if len(tr) < 12 or len(c) < 8: continue
            for name, feats in (("gap", ["lgap"]), ("gap+profile", ["lgap", "lsd", "ahead", "sd_t", "head"])):
                Xtr, ytr = design(tr, feats), tr.y.values
                al = 1e-6 if name == "gap" else loo_alpha(Xtr, ytr)
                f_ = ridge(Xtr, ytr, al)
                rows.append(dict(rule=rule, test=te, train=",".join(b for b in sub if b != te), model=name, alpha=al, n_train=len(tr), n_test=len(c),
                                 r2_train=r2s(ytr, f_(Xtr)), r2_test=r2s(c.y.values, f_(design(c, feats)))))
    # Kendall tau of rule orderings across targets (depth at the cap)
    for b, f in data.items():
        W = f.pivot_table(index="target", columns="rule", values="d", aggfunc="first").replace(np.inf, np.nan)
        W = W[[c for c in R2RULES if c in W]]
        W = W.dropna(thresh=max(3, int(0.7 * W.shape[1]))).apply(lambda r: r.rank(), axis=1)
        taus = [np.nan]
        from scipy.stats import kendalltau
        tl = []
        for i, j in itertools.combinations(range(len(W)), 2):
            a, c = W.iloc[i], W.iloc[j]; ok = a.notna() & c.notna()
            if ok.sum() >= 3: tl.append(kendalltau(a[ok], c[ok])[0])
        rows_ct.append(dict(board=b, n_targets=len(W), mean_pairwise_tau=float(np.nanmean(tl)), q25=float(np.nanquantile(tl, .25)), q75=float(np.nanquantile(tl, .75))))

# ------------------------------------------------------------------ R5 units
def r5(rows):
    from scipy.stats import kendalltau
    for b, (_, bf, _) in BOARDS.items():
        try: bs = pd.read_csv(R / (bf + ".csv"))
        except FileNotFoundError: continue
        if "Bstar_head" not in bs: continue
        u = {k: bs.pivot_table(index="target", columns="rule", values=c, aggfunc="first").replace(np.inf, np.nan) for k, c in
             (("points", "Bstar_pts"), ("sigma", "Bstar_sig"), ("headroom", "Bstar_head"))}
        med = {k: v.median() for k, v in u.items()}
        for k1, k2 in (("points", "sigma"), ("points", "headroom"), ("sigma", "headroom")):
            rules = [r for r in med[k1].index if np.isfinite(med[k1][r]) and np.isfinite(med[k2][r])]
            rows.append(dict(board=b, kind="tau_of_median_Bstar_orderings", a=k1, b=k2, value=kendalltau(med[k1][rules], med[k2][rules])[0], n=len(rules)))
        for A_ in ("median", "plurality", "copeland", "borda", "min", "geo"):
            sh = {k: float((v[A_] < v["mean"]).mean()) for k, v in u.items() if A_ in v}
            rows.append(dict(board=b, kind=f"share_{A_}_cheaper_than_mean_Bstar", **{f"{k}": v for k, v in sh.items()}, n=len(bs.target.unique())))
        for k, v in u.items():
            for rname in v.columns: rows.append(dict(board=b, kind="median_Bstar", a=k, b=rname, value=float(v[rname].median()), n=int(v[rname].notna().sum())))

# ------------------------------------------------------------------ R4 (E2)
def r4(rows, rows_b):
    for name, f in (("helm57", "e2_helm57.csv"), ("ollfine", "e2_ollfine_clean.csv")):
        try: E = pd.read_csv(R / f)
        except FileNotFoundError: continue
        Er = E[E.kind == "random"]
        for s in sorted(Er.sig.unique()):
            for rt in ("median", "plurality", "copeland", "borda", "q75", "min"):
                recs = []
                for m_, g in Er[Er.sig == s].groupby("m"):
                    P = g.pivot_table(index=["rep", "rank"], columns="rule", values="frac", aggfunc="first")
                    if rt not in P or "mean" not in P: continue
                    ok = P[rt].notna() & P["mean"].notna() & (P["mean"] > 0) & (P[rt] > 0)
                    reps = P.index.get_level_values("rep")
                    lr = np.log(P[rt] / P["mean"]).where(ok)
                    recs.append(pd.DataFrame({"m": m_, "rep": reps, "lr": lr.values}))
                D = pd.concat(recs).dropna()
                if D.m.nunique() < 3: continue
                def slope(d): return np.polyfit(np.log(d.m.values), d.lr.values, 1)[0]
                # cluster = (m, rep) subset; resample subsets within each m
                keys = {m_: [g for _, g in d.groupby("rep")] for m_, d in D.groupby("m")}
                sl = []
                for _ in range(500):
                    parts = []
                    for m_, lst in keys.items():
                        pick = RNG.integers(0, len(lst), len(lst)); parts += [lst[i] for i in pick]
                    sl.append(slope(pd.concat(parts)))
                med_by_m = D.groupby("m").lr.mean().to_dict()
                rows.append(dict(board=name, sig_budget=s, rule=rt, slope_logratio_on_logm=slope(D), lo=np.quantile(sl, .025), hi=np.quantile(sl, .975),
                                 n=len(D), **{f"meanlogratio_m{m_}": v for m_, v in med_by_m.items()}))
        # mean-breadth fraction vs m, per rule (cardinal: the fraction falls with m?)
        for (s, rr, m_), g in E[E.kind.isin(["random", "free_all"])].groupby(["sig", "rule", "m"]):
            rows_b.append(dict(board=name, sig_budget=s, rule=rr, m=m_, feasible=g.feasible.mean(), frac_median=g.frac.median(), frac_mean=g.frac.mean(), n=len(g)))
        if name == "ollfine":
            for (kind, s, rr), g in E[E.kind.isin(["bundled", "free_all"])].groupby(["kind", "sig", "rule"]):
                rows_b.append(dict(board=name + "_bundled_vs_free", sig_budget=s, rule=rr, m=int(g.m.iloc[0]), feasible=g.feasible.mean(), frac_median=g.frac.median(), frac_mean=g.frac.mean(), n=len(g), kind=kind))

def main():
    out = {}
    for fn, name in ((r1, "R1_breadth_vs_mean"), (r2, "R2_cheapest_in_depth"), (paired_ratio, "R2b_paired_log_depth_ratio"), (r5, "R5_unit_robustness")):
        rows = []; fn(rows); out[name] = pd.DataFrame(rows); out[name].to_csv(T / f"{name}.csv", index=False)
    rows, rows_ct = [], []; r3(rows, rows_ct)
    pd.DataFrame(rows).to_csv(T / "R3_heldout_predictors.csv", index=False); pd.DataFrame(rows_ct).to_csv(T / "R3b_kendall_across_targets.csv", index=False)
    rows, rows_b = [], []; r4(rows, rows_b)
    pd.DataFrame(rows).to_csv(T / "R4_slope_vs_m.csv", index=False); pd.DataFrame(rows_b).to_csv(T / "E2_breadth_fraction_vs_m.csv", index=False)
    print("written", [p.name for p in sorted(T.glob("R*.csv"))])

if __name__ == "__main__":
    main()
