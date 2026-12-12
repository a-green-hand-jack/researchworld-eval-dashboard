"""Aggregate raw runs into the contract files (figtab-repo CONTRACT.md) in ../results/. Usage: python3 code/make_results.py
Reads results/grid_*.csv, raw_*_{noise,field,task,perm,factor,tasksub}.csv, heur_*.csv, frontier_*.csv, uplift_pct_oll.csv if present;
writes frontier/ratio/ratio_null/feasibility/dose/heuristics/summary/leaderboards .csv + .meta.json. Missing raw inputs -> that part is skipped (reported)."""
import os, json, subprocess, hashlib
import numpy as np, pandas as pd
from run_grid import setup, targets_for
from stats import density_stat, borda_relaxed_lb
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
LBN = {"helm": "helm_mmlu", "oll": "oll"}
rng = np.random.default_rng(20261125)
def P(f): return os.path.join(R, f)
def have(f): return os.path.exists(P(f))
commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=R).stdout.strip()
CS = json.load(open(os.path.join(R, "data_checksums.json")))
SHA = {"helm": CS["mmlu/benchmark_output/releases/v1.13.0/groups/mmlu_subjects.json"], "oll": CS["oll/contents.parquet"]}
VER = {"helm": "HELM MMLU v1.13.0 (2025-01-10)", "oll": "OLL contents 9c09a7cae43334062a82cb164f2ef255013dafa2 (2025-03-20)"}
def meta(name, **kw):
    m = dict(data_version=VER, data_sha256=SHA, generator_commit=commit, generator="code/make_results.py", seed=20261125,
             ci="lo/hi = 95% percentile interval over the binomial score-noise bootstrap (independent per model and task; an upper bound on measurement noise) unless the column says otherwise",
             tie_rule="Borda ties count 1/2; a tied rival is passed at zero cost; weak first (target >= every rival)", first="weak (infimum of strict first)",
             cost_units="points = sum over tasks of uplift on the 0-100 scale; z = sum of uplift / sigma_j (field sd before investment)")
    m.update(kw); json.dump(m, open(P(name + ".meta.json"), "w"), indent=1)
def rname(rule, n):
    if rule.startswith("L"):
        k = int(rule[1:]); med = (n + 1) // 2 if n % 2 else n // 2 + 1
        return "max" if k == 1 else "min" if k == n else "median" if k == med else rule
    return rule
def pct(x, lo=2.5, hi=97.5):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    return (np.nan, np.nan) if len(x) == 0 else tuple(np.percentile(x, [lo, hi]))
def wilson(k, n, z=1.96):
    if n == 0: return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); w = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - w) / d), min(1.0, (c + w) / d))
def load_grid(lb, field="all"):
    f = f"grid_{lb}_{field}.csv"
    if not have(f): return None
    d = pd.read_csv(P(f)); n = 57 if lb == "helm" else 6; d["optimal"] = d.optimal.astype(object); d["feasible"] = d.feasible.astype(object)
    fo = f"grid_ordinal_{lb}_{field}.csv"   # plurality and Copeland point estimates (run_ordinal.py grid)
    if have(fo):
        o = pd.read_csv(P(fo)); o["optimal"] = o.optimal.astype(object); o["feasible"] = o.feasible.astype(object); d = pd.concat([d, o], ignore_index=True)
    # ILPs that hit the time limit without an incumbent are unsolved, not infeasible; longer re-solves (resolve_borda.py) replace them
    for rf in sorted(x for x in os.listdir(R) if x.startswith(f"resolve_{lb}_{field}_") and x.endswith(".csv")):
        rs = pd.read_csv(P(rf))
        for _, row in rs.iterrows():
            m = (d.rule == "borda") & (d.cap == row.cap) & (d.unit == row.unit) & (d.rank_mean == row.rank_mean) & d.K.isna()
            if row.optimal and m.any():
                for c in ("cost", "breadth", "l1", "passes"): d.loc[m, c] = row[c]
                d.loc[m, "feasible"] = bool(row.feasible); d.loc[m, "optimal"] = True
    d["unsolved"] = d.rule.isin(["borda", "copeland"]) & (d.optimal.astype(str) == "False") & ~np.isfinite(d.cost)
    d["feasible"] = d.feasible.astype(object); d.loc[d.unsolved, ["cost", "feasible"]] = np.nan
    d["rule"] = d.rule.map(lambda r: rname(r, n)); d["unit"] = d.unit.map({"pts": "points", "z": "z"}); d["leaderboard"] = LBN[lb]
    return d
def load_raw(lb, kind):
    f = f"raw_{lb}_{kind}.csv"
    if not have(f): return None
    d = pd.read_csv(P(f)); n = 57 if lb == "helm" else 6
    d["rule"] = d.rule.map(lambda r: rname(r, n))
    if kind == "perm":  # Borda ILPs that were unsolved at 60 s are replaced by longer re-solves (resolve_perm.py); rows still unsolved keep NaN
        for rf in sorted(x for x in os.listdir(R) if x.startswith(f"resolve_perm_{lb}_") and x.endswith(".csv")):
            rs = pd.read_csv(P(rf)); rs = rs[np.isfinite(rs.cost)]
            d["optimal"] = d.optimal.astype(object)
            for _, r in rs.iterrows():
                m = (d.rep == r.rep) & (d.rank0 == r.rank0) & (d.rule == r.rule) & ~np.isfinite(d.cost)
                d.loc[m, "cost"] = r.cost; d.loc[m, "optimal"] = bool(r.optimal)
        bb = d[d.rule.isin(["borda", "borda_z"])]
        print(f"perm null {lb}: Borda ILPs without a value (unsolved) after re-solves: {int((~np.isfinite(bb.cost)).sum())} of {len(bb)}")
    return d
def point_cost(g, rank, rule, unit, cap="ceiling"):
    x = g[(g.rank_mean == rank) & (g.rule == rule) & (g.unit == unit) & (g.cap == cap) & g.K.isna()]
    return x.cost.iloc[0] if len(x) else np.nan
done, skipped = [], []
def check(df, keys, name, frac=(), ordered=()):
    """aggregation assertions: unique keys, no missing key values, fractions in [0,1], lo <= cost <= hi where all are present"""
    assert not df.duplicated(keys).any(), f"{name}: duplicate keys {df[df.duplicated(keys, keep=False)][keys].head()}"
    assert not df[keys].isna().any().any(), f"{name}: missing key values"
    for c in frac: assert df[c].dropna().between(0, 1).all(), f"{name}: {c} outside [0,1]"
    for lo_, mid_, hi_ in ordered:
        d = df[[lo_, mid_, hi_]].dropna()
        bad = d[(d[lo_] > d[hi_] + 1e-9)]; assert len(bad) == 0, f"{name}: {lo_} > {hi_} in {len(bad)} rows"

# ---------------- ratio.csv, ratio_null.csv ----------------
ratio_rows, null_rows = [], []
for lb in ("helm", "oll"):
    S, names, _ = setup(lb, "all"); tg = dict(targets_for(lb, S)); n = S.shape[1]
    G = load_grid(lb)
    if G is None: skipped.append(f"ratio {lb}"); continue
    noise, fld, tsk = load_raw(lb, "noise"), load_raw(lb, "field"), load_raw(lb, "task")
    for r, t in tg.items():
        st = density_stat(S, t)
        lbd = borda_relaxed_lb(S, t)
        for unit, mr, br, pig, gg in (("points", "mean", "borda", st["pi_pts"] / st["g_pts"] if st["g_pts"] > 0 else np.nan, st["g_pts"]),
                                      ("z", "mean", "borda", st["pi_z"] / st["g_z"] if st["g_z"] > 0 else np.nan, st["g_pts"])):
            cm, cb = point_cost(G, r, "mean", unit), point_cost(G, r, "borda", unit)
            if np.isnan(cm) or np.isnan(cb): continue
            row = dict(leaderboard=LBN[lb], target=names[t], rank0=r, field="all", unit=unit, R=cb / cm if cm > 0 else np.nan, lo=np.nan, hi=np.nan,
                       pi_over_g=pig, g_points=gg, cfp_mean=cm, cfp_borda=cb, L_lb=st["L_lb"], m_t=st["m_t"], relaxed_lb=lbd if unit == "points" else np.nan)
            mk, bk = ("mean", "borda") if unit == "points" else ("mean_z", "borda_z")
            for tag, raw in (("", noise), ("_field", fld), ("_task", tsk)):
                if raw is None: row["lo" + tag if tag else "lo"] = np.nan; row["hi" + tag if tag else "hi"] = np.nan; continue
                a = raw[(raw.rank0 == r) & (raw.rule == mk)].set_index("rep").cost; b = raw[(raw.rank0 == r) & (raw.rule == bk)].set_index("rep").cost
                if len(a) == 0 or len(b) == 0:
                    lo = hi = np.nan
                else:
                    ratio = (b / a.where(a > 0)).dropna(); lo, hi = pct(ratio)
                row["lo" + tag], row["hi" + tag] = lo, hi
            ratio_rows.append(row)
    for kind in ("perm", "factor"):
        raw = load_raw(lb, kind)
        if raw is None: skipped.append(f"null {kind} {lb}"); continue
        for unit, mk, bk, pi_c, g_c in (("points", "mean", "borda", "pi_pts", "g_pts"), ("z", "mean_z", "borda_z", "pi_z", "g_z")):
            a = raw[raw.rule == mk].set_index(["rep", "rank0"]); b = raw[raw.rule == bk].set_index(["rep", "rank0"])
            df = pd.DataFrame({"cm": a.cost, "cb": b.cost, "pi": a[pi_c], "g": a[g_c]}).dropna()
            df = df[(df.cm > 0) & (df.g > 0) & (df.pi > 0)]; df["R"] = df.cb / df.cm; df["x"] = df.pi / df.g
            bins = np.quantile(df.x, np.linspace(0, 1, 9)); bins[-1] += 1e-9
            for i in range(8):
                s = df[(df.x >= bins[i]) & (df.x < bins[i + 1])]
                if len(s) < 5: continue
                lo, hi = pct(s.R); null_rows.append(dict(leaderboard=LBN[lb], unit=unit, null={"perm": "colperm", "factor": "factor"}[kind],
                                                         x=float(s.x.median()), lo=lo, hi=hi, mid=float(s.R.median()), n=len(s), x_lo=float(bins[i]), x_hi=float(bins[i + 1])))
# OLL field variants (point estimates only; rank0 = mean rank within the variant)
for field in ("nomerge", "onefam", "dedup"):
    G = load_grid("oll", field)
    if G is None: skipped.append(f"ratio oll {field}"); continue
    S, names, _ = setup("oll", field); tg = dict(targets_for("oll", S))
    for r, t in tg.items():
        st = density_stat(S, t); lbd = borda_relaxed_lb(S, t)
        for unit, pig, gg in (("points", st["pi_pts"] / st["g_pts"] if st["g_pts"] > 0 else np.nan, st["g_pts"]), ("z", st["pi_z"] / st["g_z"] if st["g_z"] > 0 else np.nan, st["g_pts"])):
            cm, cb = point_cost(G, r, "mean", unit), point_cost(G, r, "borda", unit)
            if np.isnan(cm) or np.isnan(cb): continue
            ratio_rows.append(dict(leaderboard=LBN["oll"], target=names[t], rank0=r, field=field, unit=unit, R=cb / cm if cm > 0 else np.nan, lo=np.nan, hi=np.nan, pi_over_g=pig, g_points=gg,
                                   cfp_mean=cm, cfp_borda=cb, L_lb=st["L_lb"], m_t=st["m_t"], relaxed_lb=lbd if unit == "points" else np.nan, lo_field=np.nan, hi_field=np.nan, lo_task=np.nan, hi_task=np.nan))
if ratio_rows:
    rt = pd.DataFrame(ratio_rows); check(rt, ["leaderboard", "rank0", "field", "unit"], "ratio", ordered=[("lo", "R", "hi"), ("lo_field", "R", "hi_field")]); rt.to_csv(P("ratio.csv"), index=False, na_rep="NA"); meta("ratio", note="lo_field/hi_field: 80% family-cluster subsample of rivals (target's family kept); lo_task/hi_task: bootstrap of tasks (HELM only). relaxed_lb: exact lower bound on CFP_borda from the pass-count relaxation (post hoc).")
    done.append("ratio.csv")
if null_rows: pd.DataFrame(null_rows).to_csv(P("ratio_null.csv"), index=False, na_rep="NA"); meta("ratio_null", note="band for R (2.5/50/97.5 pct) over 8 equal-count bins of pi/g pooled over replicates and targets with mean-rank <= 20 of the null matrix; colperm = each task column permuted independently across models; factor = rank-2 factor model matched to the leaderboard, rows of factor scores resampled, independent Gaussian residuals. Borda ILPs unsolved at 60 s were re-solved at 180 s (resolve_perm.py); instances still without an incumbent are excluded from the band (OLL colperm: 42 of 480 Borda solves, HELM: 0 of 4000), and a solve that hit 180 s with an incumbent contributes an upper bound on CFP_borda, so the OLL colperm band is conditional on solved instances and, for the upper bins, biased slightly high"); done.append("ratio_null.csv")

# ---------------- ratio_ordinal.csv: plurality and Copeland against the mean rule ----------------
ro = []
for lb in ("helm", "oll"):
    G = load_grid(lb)
    if G is None or "plurality" not in set(G.rule): continue
    S, names, _ = setup(lb, "all"); tg = dict(targets_for(lb, S))
    noise = load_raw(lb, "noise"); on = pd.read_csv(P(f"raw_ordinal_{lb}_noise.csv")) if have(f"raw_ordinal_{lb}_noise.csv") else None
    for rule in ("plurality", "copeland"):
        for unit, mk in (("points", "mean"), ("z", "mean_z")):
            for r, t in tg.items():
                cm, cr = point_cost(G, r, "mean", unit), point_cost(G, r, rule, unit)
                lo = hi = np.nan; n_b = 0
                if on is not None and noise is not None and r <= 20:
                    a = noise[(noise.rank0 == r) & (noise.rule == mk)].set_index("rep").cost
                    b = on[(on.rank0 == r) & (on.rule == rule) & (on.unit == ("pts" if unit == "points" else "z"))].set_index("rep").cost
                    ratio = (b / a.where(a > 0)).dropna(); ratio = ratio[np.isfinite(ratio)]; n_b = len(ratio)
                    if n_b >= 5: lo, hi = pct(ratio)
                ro.append(dict(leaderboard=LBN[lb], target=names[t], rank0=r, rule=rule, unit=unit, cfp_rule=cr, cfp_mean=cm, R=(cr / cm if (cm > 0 and np.isfinite(cr)) else np.nan), lo=lo, hi=hi, n_boot=n_b))
if ro:
    ro = pd.DataFrame(ro); ro.to_csv(P("ratio_ordinal.csv"), index=False, na_rep="NA")
    meta("ratio_ordinal", note="R = CFP_rule / CFP_mean under ceiling caps (points: sum of uplifts; z: sum of uplift/sigma_j), field = all, one row per target; NA when the rule is infeasible or unsolved (Copeland ILP stopped at 60 s without an incumbent) or CFP_mean = 0. lo/hi = 2.5/97.5 pct of the ratio over the binomial score-noise replicates (same replicate matrices as ratio.csv, targets of mean-rank <= 20 only; an upper bound on noise, not centred on R; HELM and OLL replicate counts in n_boot, rows with fewer than 5 finite ratios have NA). plurality: score = number of tasks held (ties split), the target must be at least the best rival on a task to hold it; copeland: pairwise task-majority, task ties count for neither side, pairwise ties 1/2. weak first, same infimum convention as the other rules (code/cfp_ordinal.py; brute-force check in ordinal_check.json)")
    done.append("ratio_ordinal.csv")

# ---------------- feasibility.csv, leaderboards rows ----------------
feas, lbrows = [], []
for lb in ("helm", "oll"):
    for field in (("all",) if lb == "helm" else ("all", "nomerge", "onefam", "dedup")):
        G = load_grid(lb, field)
        if G is None: skipped.append(f"grid {lb} {field}"); continue
        S, names, _ = setup(lb, field)
        G = G[G.K.isna()]
        nuns = int(G.unsolved.sum()); G = G[~G.unsolved]
        if nuns: print(f"{lb} {field}: {nuns} unsolved Borda ILP rows (time limit, no incumbent) excluded from feasibility")
        bins = [(1, 5), (6, 10), (11, 20), (21, 60)] if lb == "helm" else [(1, 5), (6, 10), (11, 20), (21, 50), (51, 200)]
        for (rule, cap), g in G[G.unit == "points"].groupby(["rule", "cap"]):
            q = cap.replace("plaus", "") if cap.startswith("plaus") else {"uniform1": "u1", "uniform2": "u2", "uniform5": "u5", "uniform10": "u10", "uniform20": "u20"}.get(cap, cap)
            for lo_, hi_ in bins:
                s = g[(g.rank_mean >= lo_) & (g.rank_mean <= hi_)]
                if len(s) == 0: continue
                k = int(s.feasible.sum()); l, h = wilson(k, len(s))
                feas.append(dict(leaderboard=LBN[lb], rule=rule, field=field, rank_lo=lo_, rank_hi=hi_, q=q, feasible_frac=k / len(s), lo=l, hi=h, n_targets=len(s)))
        lbrows.append(dict(leaderboard=LBN[lb], field=field, n_models=len(S), n_tasks=S.shape[1], n_targets=G.rank_mean.nunique(), n_unsolved_borda_rows=nuns,
                           cap_rule="ceiling; best_observed; " + ("plausible-uplift q in {.5,.75,.9,.95} from 549 OLL base->fine-tune pairs" if lb == "oll" else "uniform u in {1,2,5,10,20} points (no base/fine-tune pairs)"),
                           data_version=VER[lb], data_sha=SHA[lb]))
if feas: check(pd.DataFrame(feas), ["leaderboard", "rule", "field", "rank_lo", "rank_hi", "q"], "feasibility", frac=["feasible_frac", "lo", "hi"]); pd.DataFrame(feas).to_csv(P("feasibility.csv"), index=False, na_rep="NA"); meta("feasibility", note="lo/hi = Wilson 95% interval over targets (not over noise). q: ceiling, best_observed, OLL plausible-uplift quantile, HELM uniform cap u<k> points. Borda on OLL was solved only for caps ceiling and q in {.5,.9,.95}."); done.append("feasibility.csv")
if lbrows: pd.DataFrame(lbrows).to_csv(P("leaderboards.csv"), index=False); meta("leaderboards"); done.append("leaderboards.csv")

# ---------------- frontier.csv ----------------
fr = []
for lb in ("helm", "oll"):
    f = f"frontier_{lb}.csv"
    if not have(f): skipped.append(f"frontier {lb}"); continue
    d = pd.read_csv(P(f)); d["rule"] = d.rule
    for (rank0, target, rule, unit, K), g in d.groupby(["rank0", "target", "rule", "unit", "K"]):
        pt = g[g.rep == 0].cost.iloc[0]; bs = g[g.rep > 0].cost
        fin = bs[np.isfinite(bs)]; lo, hi = pct(fin) if len(fin) >= 0.5 * len(bs) else (np.nan, np.nan)
        fr.append(dict(leaderboard=LBN[lb], target=target, rank0=rank0, rule=rule, unit=unit, k=K, cost=pt if np.isfinite(pt) else np.nan, lo=lo, hi=hi,
                       feasible=bool(np.isfinite(pt)), frac_feasible_boot=float(np.isfinite(bs).mean())))
if fr: check(pd.DataFrame(fr), ["leaderboard", "rank0", "rule", "unit", "k"], "frontier", frac=["frac_feasible_boot"], ordered=[("lo", "cost", "hi")]); pd.DataFrame(fr).to_csv(P("frontier.csv"), index=False, na_rep="NA"); meta("frontier", note="k = max number of tasks touched; cost NA when infeasible at k under ceiling caps; CI NA when fewer than half of the bootstrap draws are feasible"); done.append("frontier.csv")

# ---------------- dose.csv ----------------
dose = []
for lb in ("helm", "oll"):
    G = load_grid(lb)
    if G is None: continue
    S, names, _ = setup(lb, "all"); tg = dict(targets_for(lb, S)); noise = load_raw(lb, "noise")
    for rule in ("mean", "borda", "median", "max", "min", "plurality", "copeland"):
        for unit in ("points", "z"):
            for r, t in tg.items():
                c = point_cost(G, r, rule, unit)
                if np.isnan(c): continue
                st = density_stat(S, t)
                dose.append(dict(leaderboard=LBN[lb], rule=rule, unit=unit, x_kind="rank", x=r, cfp=c, lo=np.nan, hi=np.nan, n_targets=1))
                dose.append(dict(leaderboard=LBN[lb], rule=rule, unit=unit, x_kind="gap", x=st["g_pts"] if unit == "points" else st["g_z"], cfp=c, lo=np.nan, hi=np.nan, n_targets=1))
    if noise is not None:
        on = pd.read_csv(P(f"raw_ordinal_{lb}_noise.csv")) if have(f"raw_ordinal_{lb}_noise.csv") else None
        for rule, mk in (("mean", "mean"), ("borda", "borda"), ("median", "median"), ("max", "max"), ("min", "min"), ("plurality", "plurality"), ("copeland", "copeland")):
            for r in sorted(noise.rank0.unique()):
                if mk in ("plurality", "copeland"):
                    if on is None: continue
                    x = on[(on.rank0 == r) & (on.rule == mk) & (on.unit == "pts")].cost
                else: x = noise[(noise.rank0 == r) & (noise.rule == mk)].cost
                lo, hi = pct(x)
                for d_ in dose:
                    if d_["leaderboard"] == LBN[lb] and d_["rule"] == rule and d_["unit"] == "points" and d_["x_kind"] in ("rank", "gap") and d_["x"] == (r if d_["x_kind"] == "rank" else d_["x"]) and d_["x_kind"] == "rank" and d_["x"] == r:
                        d_["lo"], d_["hi"] = lo, hi
    ts = load_raw(lb, "tasksub")
    if ts is not None:
        for rule in ("mean", "borda", "median", "max", "min"):
            for m, g in ts[ts.rule == rule].groupby("m"):
                per_rep = g.groupby("rep").cost.median(); lo, hi = pct(per_rep)
                dose.append(dict(leaderboard=LBN[lb], rule=rule, unit="points", x_kind="n_tasks", x=int(m), cfp=float(per_rep.median()), lo=lo, hi=hi, n_targets=g.rank0.nunique()))
if dose: pd.DataFrame(dose).to_csv(P("dose.csv"), index=False, na_rep="NA"); meta("dose", note="Holds, per leaderboard: (1) x_kind=rank and x_kind=gap: one target per row (n_targets = 1), the grid targets (HELM mean-ranks 1-20, 25, 30, 40, 50, 60; OLL 1-50, 60, 70, 80, 100, 125, 150, 200), ceiling caps, field = all; x is the target's mean-rank, or its gap g to the leader in mean points (g_pts, or g_z in z units); cfp = point estimate; lo/hi = 2.5/97.5 pct of the binomial score-noise bootstrap, only for x_kind=rank, ranks <= 20 and points (HELM 100 replicates, OLL 24; plurality and copeland HELM 40, OLL 16; an upper bound on noise, not centred on cfp); gap rows carry no interval. (2) x_kind=n_tasks (HELM only; rules mean, borda, max): the CFP under m tasks drawn without replacement (m = 5, 10, 20, 30, 40; 40 replicates; the same m tasks for all targets of a replicate), cfp = median over replicates of the median over targets with mean-rank <= 20 (targets fixed by their mean-rank on the full field), lo/hi = 2.5/97.5 pct over replicates; median and min are absent (their k indices are not defined on the subsample) and so are plurality and copeland; OLL has no n_tasks rows (n = 6)"); done.append("dose.csv")

# ---------------- heuristics.csv ----------------
hs = []
for lb in ("helm", "oll"):
    f = f"heur_{lb}.csv"
    if not have(f): skipped.append(f"heur {lb}"); continue
    d = pd.read_csv(P(f)); d["rule"] = d.rule.map(lambda r: rname(r, 57 if lb == "helm" else 6))
    for rule, g in d.groupby("rule"):
        g = g[g.optimum > 1e-9]
        for hn in ("uniform", "weakest", "strongest", "random", "greedy"):
            if hn not in g or g[hn].isna().all(): continue
            ex = g[hn] / g.optimum - 1; fin = ex[np.isfinite(ex)]
            bs = [np.median(rng.choice(fin.values, len(fin))) for _ in range(1000)] if len(fin) else [np.nan]
            hs.append(dict(leaderboard=LBN[lb], rule=rule, heuristic=hn, excess_median=float(fin.median()) if len(fin) else np.nan, lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)),
                           n_targets=len(g), infeasible_frac=float((~np.isfinite(ex)).mean())))
if hs: check(pd.DataFrame(hs), ["leaderboard", "rule", "heuristic"], "heuristics", frac=["infeasible_frac"]); pd.DataFrame(hs).to_csv(P("heuristics.csv"), index=False, na_rep="NA"); meta("heuristics", note="targets with mean-rank <= 20, ceiling caps, points; excess = cost/optimum - 1 over targets where the heuristic reached first; lo/hi = bootstrap over targets of the median; infeasible_frac = share of targets where it did not (greedy: not within its step cap of 1500 steps on HELM, 600 on OLL, so greedy medians are conditional on success; fixed-allocation heuristics fail only if a cap binds). Mean rule in points: every plan that reaches the gap costs the same, so excess ~0 by construction"); done.append("heuristics.csv")

# ---------------- summary.csv ----------------
sm = []
up = pd.read_csv(P("uplift_pct_oll.csv")) if have("uplift_pct_oll.csv") else None
UPLIFT_META = dict(note="OLL only. One row per (target, rule, unit): targets = leaderboard ranks 1-20 (rank0 = target's mean-rank on the full field, 1 = the leader, whose plan is empty), rules mean, borda, max, median, min, units points and z; 200 rows = 20 ranks x 5 rules x 2 units. The plan is the solver's cost-optimal ceiling-cap plan for that rule and unit; breadth = number of tasks touched (delta_j > 1e-9); cost = its cost in the row's unit. For each touched task j the plan's uplift delta_j (points) is converted to its empirical percentile in the observed base->fine-tune uplift distribution of that task (549 pairs, negatives kept; percentile = share of pairs with uplift <= delta_j). uplift_pct_max = max over touched tasks, uplift_pct_mean = mean over touched tasks (0 when no task is touched). Mean rule in points: every plan reaching the gap costs the same, so the reported plan equalises the percentile across tasks (smallest p with sum_j min(Q_j(p), cap_j) >= gap, scaled to hit the gap exactly); for other rules and for the z unit the plan is the solver's minimiser, ties not broken (a different optimal plan can have another percentile). Weak first (target >= every rival), Borda ties 1/2. Point values from the exact solvers; no bootstrap interval", generator_script="code/uplift_pct.py")
if up is not None: meta("uplift_pct_oll", **UPLIFT_META)
for lb in ("helm", "oll"):
    G = load_grid(lb)
    if G is None: continue
    capf = "plaus0.9" if lb == "oll" else "uniform10"
    for rule in sorted(G.rule.unique()):
        for unit in ("points", "z"):
            g = G[(G.rule == rule) & (G.unit == unit) & (G.cap == "ceiling") & G.K.isna() & (G.rank_mean <= 20)]
            if len(g) == 0: continue
            v = g.cost.values; bs = [np.median(rng.choice(v, len(v))) for _ in range(1000)]
            fg = G[(G.rule == rule) & (G.unit == unit) & (G.cap == capf) & G.K.isna() & (G.rank_mean <= 20)]
            fl, fh = wilson(int(fg.feasible.sum()), len(fg)) if len(fg) else (np.nan, np.nan)
            upm = np.nan
            if up is not None and lb == "oll":
                u = up[(up.rule == rule) & (up.unit == unit)]
                if len(u): upm = float(u.uplift_pct_max.median())
            sm.append(dict(leaderboard=LBN[lb], rule=rule, unit=unit, cfp_median=float(np.median(v)), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)),
                           feasible_frac=float(fg.feasible.mean()) if len(fg) else np.nan, f_lo=fl, f_hi=fh, n_targets=len(g), uplift_pct_median=upm))
if sm: check(pd.DataFrame(sm), ["leaderboard", "rule", "unit"], "summary", frac=["feasible_frac", "f_lo", "f_hi"]); pd.DataFrame(sm).to_csv(P("summary.csv"), index=False, na_rep="NA"); meta("summary", note="targets: mean-rank <= 20, ceiling caps; lo/hi = bootstrap over targets of the median; feasible_frac under OLL plausible-uplift q=0.9 / HELM uniform cap 10 points; uplift_pct_median = median over targets of the max over tasks of the empirical uplift percentile of the cost-optimal plan (OLL only; mean: plan equalising the percentile)"); done.append("summary.csv")

# ---------------- s1_replay.csv (OLL: observed fine-tune uplifts replayed onto top-50 targets) ----------------
if have("s1_oll.csv"):
    s1 = pd.read_csv(P("s1_oll.csv")); out = []
    rules = [c[5:] for c in s1.columns if c.startswith("rank_")]
    for sc in sorted(s1.scale.unique()):
        for rk_band, (a, b) in {"2-10": (2, 10), "11-50": (11, 50)}.items():
            g = s1[(s1.scale == sc) & (s1.rank0 >= a) & (s1.rank0 <= b)]
            tg = sorted(g.rank0.unique())
            for rl in rules:
                per = g.groupby("rank0").apply(lambda x: (x["rank_" + rl] == 1).mean())
                bs = [per.values[rng.integers(0, len(per), len(per))].mean() for _ in range(1000)]  # cluster bootstrap over targets
                out.append(dict(leaderboard="OLL", scale=sc, rank_band=rk_band, rule=rname(rl, 6) if rl.startswith("L") else rl, frac_first=float(per.mean()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)),
                                n_targets=len(tg), n_pairs=int(g.pair.nunique())))
    out = pd.DataFrame(out); check(out, ["leaderboard", "scale", "rank_band", "rule"], "s1_replay", frac=["frac_first", "lo", "hi"]); out.to_csv(P("s1_replay.csv"), index=False); meta("s1_replay", note="fraction of (target, observed base->fine-tune uplift vector) pairs that give the target rank 1 (no rival strictly above) under the rule (rank counted as 1 + number of rivals strictly above); uplift vector = all six task differences of an observed pair, scaled by 'scale', applied to the target, clipped to [0,100]; targets averaged first, interval = bootstrap over targets (pairs within a target are not independent)"); done.append("s1_replay.csv")
else: skipped.append("s1 oll")
# ---------------- sstar.csv, sstar_summary.csv (OLL fine-tune equivalents; run_sstar.py) ----------------
parts = [P(f) for f in ("sstar_oll_raw_0.csv", "sstar_oll_raw_1.csv") if os.path.exists(P(f))]
if len(parts) == 2:
    ss = pd.concat([pd.read_csv(f) for f in parts]); rows_, per = [], {}
    for (r, rule), g in ss.groupby(["rank0", "rule"]):
        v = g.sstar.values; ok = np.isfinite(v); n_ = len(v); f_ = ok.mean(); vf = v[ok]
        bs_f, bs_m = [], []
        for _ in range(1000):
            b = v[rng.integers(0, n_, n_)]; k = np.isfinite(b); bs_f.append(k.mean())
            if k.any(): bs_m.append(np.median(b[k]))
        per[(r, rule)] = (f_, float(np.median(vf)) if ok.any() else np.nan)
        rows_.append(dict(leaderboard="OLL", rank0=r, rule=rule, n_pairs=n_, frac_feasible=float(f_), f_lo=float(np.percentile(bs_f, 2.5)), f_hi=float(np.percentile(bs_f, 97.5)),
                          s_median=float(np.median(vf)) if ok.any() else np.nan, s_lo=float(np.percentile(bs_m, 2.5)) if bs_m else np.nan, s_hi=float(np.percentile(bs_m, 97.5)) if bs_m else np.nan,
                          s_q25=float(np.percentile(vf, 25)) if ok.any() else np.nan, s_q75=float(np.percentile(vf, 75)) if ok.any() else np.nan,
                          frac_nonmonotone=float((~g.monotone.astype(bool))[ok].mean()) if ok.any() else np.nan))
    st_ = pd.DataFrame(rows_); check(st_, ["leaderboard", "rank0", "rule"], "sstar", frac=["frac_feasible", "f_lo", "f_hi"], ordered=[("s_lo", "s_median", "s_hi")]); st_.to_csv(P("sstar.csv"), index=False, na_rep="NA")
    out = []
    for band, (a, b) in {"2-10": (2, 10), "11-20": (11, 20)}.items():
        for rule in sorted(st_.rule.unique()):
            g = st_[(st_.rule == rule) & (st_.rank0 >= a) & (st_.rank0 <= b)]
            f = g.frac_feasible.values; m = g.s_median.values
            bf = [f[(ix := rng.integers(0, len(f), len(f)))].mean() for _ in range(1000)]
            bm = [np.nanmedian(m[rng.integers(0, len(m), len(m))]) if np.isfinite(m).any() else np.nan for _ in range(1000)]
            out.append(dict(leaderboard="OLL", rank_band=band, rule=rule, n_targets=len(g), frac_feasible=float(f.mean()), f_lo=float(np.percentile(bf, 2.5)), f_hi=float(np.percentile(bf, 97.5)),
                            s_median=float(np.nanmedian(m)) if np.isfinite(m).any() else np.nan, s_lo=float(np.nanpercentile(bm, 2.5)) if np.isfinite(bm).any() else np.nan, s_hi=float(np.nanpercentile(bm, 97.5)) if np.isfinite(bm).any() else np.nan,
                            n_targets_with_feasible=int(np.isfinite(m).sum())))
    out = pd.DataFrame(out); check(out, ["leaderboard", "rank_band", "rule"], "sstar_summary", frac=["frac_feasible", "f_lo", "f_hi"]); out.to_csv(P("sstar_summary.csv"), index=False, na_rep="NA")
    nm_ = "s* = smallest multiple s in [0, 3] of an observed OLL base->fine-tune score-difference vector (all 6 tasks, negatives kept; one vector per base/fine-tune pair, " + str(ss.pair.nunique()) + " vectors) such that the target is weakly first after S_t <- clip(S_t + s u, 0, 100) against the static field; grid 0.05 then bisection (1e-3); NA = no s <= 3 works (infeasible at s <= 3). sstar.csv: one row per (target = mean-rank 2..20, rule); frac_feasible = share of vectors with a finite s*, f_lo/f_hi = 95% percentile bootstrap over the vectors; s_median/s_q25/s_q75 over the feasible vectors, s_lo/s_hi bootstrap over vectors. frac_nonmonotone = share of feasible vectors for which first place is not kept at every larger grid s (s* is then the first crossing). sstar_summary.csv: rank bands, mean over targets of frac_feasible and median over targets of s_median, CI = percentile bootstrap over targets (cluster). Ties: Borda and Copeland 1/2, plurality needs strictly above the best rival on a task, k-th-largest rules compare with tolerance 1e-12"
    meta("sstar", note=nm_); meta("sstar_summary", note=nm_); done += ["sstar.csv", "sstar_summary.csv"]
else: skipped.append("sstar")

# ---------------- S3 (OLL historical replay by Submission Date; run_s3.py writes the files, this adds metadata) ----------------
if have("s3_summary.csv"):
    nm = ("EXPLORATORY. Replay of the OLL by Submission Date: at the end of each submission date the field is every model submitted on or before it (12 models without a date left out); leader under the official mean "
          "and under each rule. s3_dates.csv: leader per rule and date; s3_events.csv: every change of the mean-rule leader (margin over the previous leader in mean points, per-task differences, n_tasks_improved, "
          "top_task_share = largest positive per-task gain over the sum of positive gains, hhi of positive gains, and whether the new leader also leads under each other rule on that date); s3_summary.csv: per rule the "
          "number of leader changes, the share of dates on which its leader differs from the mean-rule leader (dates are submission days, not weighted by time) and the share of mean-leader events at which it agrees. "
          "Survivor bias: only models still on the board are in the field, so past leaders that were later removed are absent; the date is when the model was submitted to the leaderboard, not when it was released; "
          "no repetition or noise model (point values; n_mean_events = 8 is the sample size of the event statistics)")
    for f in ("s3_summary", "s3_dates", "s3_events"): meta(f, note=nm, generator="code/run_s3.py")
    done.append("s3_*")

print("written:", done); print("skipped:", skipped)
