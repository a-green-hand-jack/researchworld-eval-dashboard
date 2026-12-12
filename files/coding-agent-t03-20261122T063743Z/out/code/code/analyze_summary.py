"""Pass 2: summaries, hypothesis tests, figures, LaTeX fragments.  python -I /work/code/analyze_summary.py
Reads results/tables/*.csv.gz (from analyze_inst.py); writes results/tables/*.csv, results/summary.json,
paper/gen/numbers.tex (macros), paper/gen/*.tex (tables) and paper/figs/*.pdf."""
import os, sys, json
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd
from analysis_lib import *
import run_main as rm

RES = "/work/results"; TAB = f"{RES}/tables"; GEN = "/work/paper/gen"; FIG = "/work/paper/figs"
for p in (GEN, FIG): os.makedirs(p, exist_ok=True)
B = 5000
inst = pd.read_csv(f"{TAB}/inst_metrics.csv.gz")
halves = pd.read_csv(f"{TAB}/halves.csv.gz")
S = {}                                          # everything cited in the paper goes through S -> numbers.tex
MODEL_NAME = {"lr": "LR", "rf": "RF", "xgb": "XGB", "mlp": "MLP"}
DS_NAME = {"pima": "Pima", "gmsc": "GMSC", "acs_income": "ACS-Inc", "acs_employment": "ACS-Emp", "german": "German", "arrhythmia": "Arrhythmia"}
EXPL_NAME = {"ke_noreg": "KernelSHAP (no L1)", "ke_def": "KernelSHAP (default)", "pe": "Permutation"}

def mac(name, val, fmt="{:.2f}"):
    S[name] = fmt.format(val) if not isinstance(val, str) else val

# ------------------------------------------------------------------ A. cell table
metrics_pair = ["pair_ov1", "pair_ov3", "pair_ov5", "pair_ov10", "pair_eq3", "pair_rbo"]
metrics_ref = ["ref_ov1", "ref_ov3", "ref_ov5", "ref_ov10", "ref_rbo", "ref_rel_l2", "ref_sign3"]
rows = []
for (ds, mk, e, m), g in inst.groupby(["dataset", "model", "explainer", "mult"]):
    g = g.sort_values("inst"); idx = boot_idx(len(g), B, 0)
    r = dict(dataset=ds, model=mk, d=int(g.d.iloc[0]), explainer=e, mult=m, N=len(g), n=int(round(rm.n_default(int(g.d.iloc[0])) * m)),
             rows=g.rows.mean(), cpu=g.cpu.mean(), ref_method=g.ref_method.iloc[0], nonzero=g.nonzero.mean())
    for c in metrics_pair + metrics_ref:
        if g[c].isna().all(): continue
        mu, lo, hi = boot_ci(g[c].values, idx=idx); r[c], r[c + "_lo"], r[c + "_hi"] = mu, lo, hi
    r["inst_reliable_share"] = (g.pair_eq3 >= 0.9).mean()
    r["ref_rel_l2_median"] = g.ref_rel_l2.median()
    for tau in (0.8, 0.9, 0.95): r[f"verdict_{tau}"] = verdict(r["pair_ov3_lo"], r["pair_ov3_hi"], tau)
    for tau in (0.8, 0.9, 0.95): r[f"rverdict_{tau}"] = verdict(r["ref_ov3_lo"], r["ref_ov3_hi"], tau)
    rows.append(r)
cells = pd.DataFrame(rows).sort_values(["dataset", "model", "explainer", "mult"])
cells.to_csv(f"{TAB}/cells.csv", index=False)

# ------------------------------------------------------------------ B. H1: default-budget verdicts
h1 = cells[cells.mult == 1].copy()
h1["ds_order"] = h1.dataset.map({d: i for i, d in enumerate(rm.DATASETS)})
tab = {}
for e in ("ke_def", "ke_noreg", "pe"):
    x = h1[h1.explainer == e]
    tab[e] = {v: int((x["verdict_0.9"] == v).sum()) for v in ("reliable", "inconclusive", "unreliable")}
    for tau in (0.8, 0.95):
        tab[e][f"reliable@{tau}"] = int((x[f"verdict_{tau}"] == "reliable").sum())
    tab[e]["n_cells"] = len(x)
    S[f"h1_{e}_rel"] = str(tab[e]["reliable"]); S[f"h1_{e}_inc"] = str(tab[e]["inconclusive"]); S[f"h1_{e}_unrel"] = str(tab[e]["unreliable"])
    S[f"h1_{e}_ncell"] = str(len(x))
    for tau in (0.8, 0.95): S[f"h1_{e}_rel{int(tau*100)}"] = str(tab[e][f"reliable@{tau}"])
    # by dimension group
    for lab, sel in (("small", x.d <= 16), ("large", x.d > 16)):
        S[f"h1_{e}_{lab}_rel"] = str(int((x[sel]["verdict_0.9"] == "reliable").sum())); S[f"h1_{e}_{lab}_n"] = str(int(sel.sum()))
json.dump(tab, open(f"{TAB}/h1_counts.json", "w"), indent=1)

# ------------------------------------------------------------------ C. H2: budget needed
n_star = []
for (ds, mk, e), g in cells[cells.explainer.isin(["ke_noreg", "pe"])].groupby(["dataset", "model", "explainer"]):
    g = g.sort_values("mult"); ok = g[g["verdict_0.9"] == "reliable"]
    drops = 0
    for a, b in zip(g.itertuples(), g.iloc[1:].itertuples()):
        if (a.pair_ov3 - b.pair_ov3) > ((a.pair_ov3_hi - a.pair_ov3_lo) / 2 + (b.pair_ov3_hi - b.pair_ov3_lo) / 2): drops += 1
    n_star.append(dict(dataset=ds, model=mk, explainer=e, d=int(g.d.iloc[0]), first_reliable_mult=ok.mult.min() if len(ok) else np.nan,
                       first_reliable_rows=ok.sort_values("mult").rows.iloc[0] if len(ok) else np.nan,
                       reliable_at_all_levels=bool(len(ok) == len(g)), never_reliable=bool(len(ok) == 0), nonmono_drops=drops, n_levels=len(g)))
n_star = pd.DataFrame(n_star); n_star.to_csv(f"{TAB}/h2_budget_needed.csv", index=False)
for e in ("ke_noreg", "pe"):
    x = n_star[n_star.explainer == e]
    S[f"h2_{e}_cells"] = str(len(x)); S[f"h2_{e}_always"] = str(int(x.reliable_at_all_levels.sum()))
    S[f"h2_{e}_never"] = str(int(x.never_reliable.sum())); S[f"h2_{e}_drops"] = str(int(x.nonmono_drops.sum()))
    S[f"h2_{e}_first_default_or_less"] = str(int((x.first_reliable_mult <= 1).sum()))

# ------------------------------------------------------------------ D. H3: default L1 truncation (d > 10)
def paired(dfa, dfb, col, seed=0):
    """per-cell paired difference a-b with CI; and pooled stratified-bootstrap mean over cells"""
    out, pooled_boot = [], []
    rs = np.random.RandomState(seed)
    items = []
    for (ds, mk), ga in dfa.groupby(["dataset", "model"]):
        gb = dfb[(dfb.dataset == ds) & (dfb.model == mk)]
        a = ga.set_index("inst")[col]; b = gb.set_index("inst")[col]; common = a.index.intersection(b.index)
        diff = (a.loc[common] - b.loc[common]).values
        if np.isnan(diff).all(): continue
        mu, lo, hi = boot_ci(diff, B, seed)
        out.append(dict(dataset=ds, model=mk, diff=mu, lo=lo, hi=hi, n=len(diff))); items.append(diff)
    pooled = np.array([[d[rs.randint(0, len(d), len(d))].mean() for d in items] for _ in range(2000)]).mean(1) if items else np.array([np.nan])
    return pd.DataFrame(out), (np.mean([d.mean() for d in items]) if items else np.nan, np.percentile(pooled, 2.5), np.percentile(pooled, 97.5))

big = inst[(inst.d > 10) & (inst.mult == 1)]
A = big[big.explainer == "ke_def"]; Bn = big[big.explainer == "ke_noreg"]
h3 = {}
for col in ("pair_ov3", "pair_ov1", "pair_ov5", "ref_ov3", "ref_ov5", "ref_rbo", "ref_rel_l2", "pair_rbo"):
    t, pooled = paired(A, Bn, col); t["metric"] = col; h3[col] = (t, pooled)
    S[f"h3_{col}_pool"] = "{:+.3f}".format(pooled[0]); S[f"h3_{col}_lo"] = "{:+.3f}".format(pooled[1]); S[f"h3_{col}_hi"] = "{:+.3f}".format(pooled[2])
pd.concat([v[0] for v in h3.values()]).to_csv(f"{TAB}/h3_paired.csv", index=False)
# the "ref" columns for lr/xgb/mlp at d>16 use an approximate reference; also pooled over exact-reference cells only
ex = big.ref_method.isin(["enum", "treeshap"]).values
for col in ("ref_ov3", "ref_ov5", "ref_rbo"):
    t, pooled = paired(A[A.ref_method.isin(["enum", "treeshap"])], Bn[Bn.ref_method.isin(["enum", "treeshap"])], col)
    S[f"h3x_{col}_pool"] = "{:+.3f}".format(pooled[0]); S[f"h3x_{col}_lo"] = "{:+.3f}".format(pooled[1]); S[f"h3x_{col}_hi"] = "{:+.3f}".format(pooled[2])
    S[f"h3x_{col}_ncell"] = str(len(t))
# fraction of features set to exactly zero by the default selection
nz = cells[(cells.explainer == "ke_def") & (cells.mult == 1)]
S["h3_nonzero_max"] = "{:.1f}".format(nz.nonzero.max())

# ------------------------------------------------------------------ E. H4: cost-matched KE vs PE (descriptive)
h4 = []
for (ds, mk), g in inst[inst.explainer.isin(["ke_noreg", "pe"])].groupby(["dataset", "model"]):
    ke = g[g.explainer == "ke_noreg"]; pe = g[g.explainer == "pe"]
    kc = ke.groupby("mult").rows.mean(); pc = pe.groupby("mult").rows.mean()
    for mult, crow in kc.items():
        if not (pc.min() <= crow <= pc.max()): continue
        lo_m = pc[pc <= crow].index.max(); hi_m = pc[pc >= crow].index.min()
        wi = 0.0 if lo_m == hi_m else (np.log(crow) - np.log(pc[lo_m])) / (np.log(pc[hi_m]) - np.log(pc[lo_m]))
        a = pe[pe.mult == lo_m].set_index("inst").pair_ov3; b = pe[pe.mult == hi_m].set_index("inst").pair_ov3
        pe_interp = (1 - wi) * a + wi * b
        k = ke[ke.mult == mult].set_index("inst").pair_ov3
        diff = (k - pe_interp).dropna().values
        mu, lo, hi = boot_ci(diff, B, 0)
        h4.append(dict(dataset=ds, model=mk, ke_mult=mult, ke_rows=crow, diff_ke_minus_pe=mu, lo=lo, hi=hi))
h4 = pd.DataFrame(h4); h4.to_csv(f"{TAB}/h4_costmatched.csv", index=False)
if len(h4):
    h4["sig_ke"] = h4.lo > 0; h4["sig_pe"] = h4.hi < 0
    S["h4_n"] = str(len(h4)); S["h4_ke_better"] = str(int(h4.sig_ke.sum())); S["h4_pe_better"] = str(int(h4.sig_pe.sum()))
    S["h4_tie"] = str(int((~h4.sig_ke & ~h4.sig_pe).sum()))
    # only comparisons where at least one explainer is not saturated
    ns = h4[(h4.diff_ke_minus_pe.abs() > 0.02)]
    S["h4_nonsat_n"] = str(len(ns))

# ------------------------------------------------------------------ F. H6: split-half self-check
def h6_pool(df, score, seed=0, Bn=500):
    cells_ = list(df.groupby(["dataset", "model", "explainer", "mult"]))
    insts = {k: g.inst.unique() for k, g in cells_}
    def stat(sel_by_cell):
        sc = np.concatenate([g.loc[g.inst.isin(sel)].eval(score).values if False else g[g.inst.isin(sel)][score].values for (k, g), sel in zip(cells_, sel_by_cell)])
        lb = np.concatenate([g[g.inst.isin(sel)]["comb_eq3_ref"].values for (k, g), sel in zip(cells_, sel_by_cell)])
        return auroc(sc, lb > 0.5)
    return stat, cells_, insts

hh = halves.copy()
hh = hh[hh.d.notna()] if "d" in hh else hh
res_h6 = {}
for e in ("ke_noreg", "pe", "both"):
    sub = hh if e == "both" else hh[hh.explainer == e]
    # restrict to cells/budgets where the label is not constant in the cell (otherwise the AUROC is uninformative)
    keep = sub.groupby(["dataset", "model", "explainer", "mult"]).comb_eq3_ref.transform(lambda x: 0 < x.mean() < 1)
    sub = sub[keep]
    if len(sub) == 0: continue
    sub = sub.copy(); sub["g"] = sub.groupby(["dataset", "model", "explainer", "mult"]).ngroup()
    key_inst = sub.groupby("g").inst.apply(lambda s: np.array(sorted(s.unique())))
    rs = np.random.RandomState(0)
    point = {s: auroc(sub[s].values, sub.comb_eq3_ref.values > 0.5) for s in ("half_ov3", "half_eq3", "gap")}
    point["gap_neg"] = auroc(sub.gap.values, sub.comb_eq3_ref.values > 0.5)
    # cluster bootstrap: resample instances within each (cell) stratum
    groups = {gid: g for gid, g in sub.groupby("g")}
    bs = {s: [] for s in ("half_ov3", "half_eq3", "gap")}
    for b in range(300):
        parts = []
        for gid, g in groups.items():
            ids = rs.choice(key_inst[gid], len(key_inst[gid]))
            parts.append(pd.concat([g[g.inst == i] for i in ids]))
        pp = pd.concat(parts)
        for s in bs: bs[s].append(auroc(pp[s].values, pp.comb_eq3_ref.values > 0.5))
    res_h6[e] = dict(n_pairs=len(sub), n_cells=len(groups), base_rate=float(sub.comb_eq3_ref.mean()),
                     **{f"auc_{s}": point[s] for s in bs}, **{f"auc_{s}_lo": float(np.nanpercentile(bs[s], 2.5)) for s in bs},
                     **{f"auc_{s}_hi": float(np.nanpercentile(bs[s], 97.5)) for s in bs},
                     p_match_given_agree=float(sub[sub.half_eq3 == 1].comb_eq3_ref.mean()), p_match_given_disagree=float(sub[sub.half_eq3 == 0].comb_eq3_ref.mean()),
                     n_agree=int((sub.half_eq3 == 1).sum()), n_disagree=int((sub.half_eq3 == 0).sum()))
json.dump(res_h6, open(f"{TAB}/h6.json", "w"), indent=1)
for e, r in res_h6.items():
    for k, v in r.items(): S[f"h6_{e}_{k}"] = "{:.3f}".format(v) if isinstance(v, float) else str(v)

# ------------------------------------------------------------------ G. H5: noise sources
nzf = f"{TAB}/noise_inst.csv.gz"
if os.path.exists(nzf) and os.path.getsize(nzf) > 100:
    nz = pd.read_csv(nzf); rows = []
    for (ds, mk), g in nz.groupby(["dataset", "model"]):
        r = dict(dataset=ds, model=mk)
        for src in ("bg", "rt"):
            x = g[g.source == src].sort_values("inst").pair_ov3.values; mu, lo, hi = boot_ci(x, B, 0); r[f"{src}"], r[f"{src}_lo"], r[f"{src}_hi"] = mu, lo, hi
        for e in ("ke_noreg", "pe"):
            x = inst[(inst.dataset == ds) & (inst.model == mk) & (inst.explainer == e) & (inst.mult == 1)].sort_values("inst").pair_ov3.values
            mu, lo, hi = boot_ci(x, B, 0); r[e], r[e + "_lo"], r[e + "_hi"] = mu, lo, hi
        r["supported_ke"] = r["ke_noreg_lo"] > max(r["bg_hi"], r["rt_hi"]); r["supported_pe"] = r["pe_lo"] > max(r["bg_hi"], r["rt_hi"])
        r["ke_exact_like"] = r["ke_noreg"] > 0.999
        rows.append(r)
    h5 = pd.DataFrame(rows); h5.to_csv(f"{TAB}/h5_noise.csv", index=False)
    S["h5_ncell"] = str(len(h5)); S["h5_ke_supported"] = str(int(h5.supported_ke.sum())); S["h5_pe_supported"] = str(int(h5.supported_pe.sum()))
    S["h5_ke_below_bg"] = str(int((h5.ke_noreg_hi < h5.bg_lo).sum())); S["h5_ke_below_rt"] = str(int((h5.ke_noreg_hi < h5.rt_lo).sum()))

# ------------------------------------------------------------------ H. reference validation
rvf = f"{TAB}/ref_validation.csv"
if os.path.exists(rvf):
    rv = pd.read_csv(rvf)
    for ds, g in rv.groupby("dataset"):
        for c in ("pe64_vs_exact_ov3", "pe64_vs_exact_rel_l2", "pe64_vs_exact_ov5", "pe64_vs_exact_sign3"):
            S[f"refval_{ds}_{c.split('_vs_exact_')[1]}"] = "{:.3f}".format(g[c].mean())
        S[f"refval_{ds}_n"] = str(len(g))

# ------------------------------------------------------------------ dump macros
DIG = {"0": "Zero", "1": "One", "2": "Two", "3": "Three", "4": "Four", "5": "Five", "6": "Six", "7": "Seven", "8": "Eight", "9": "Nine"}
def tex_name(k):
    k = k.replace("@", "at").replace(".", "p")
    return "".join(w[:1].upper() + w[1:] for w in k.split("_")).translate(str.maketrans({c: DIG[c] for c in DIG}))
names = {}
with open(f"{GEN}/numbers.tex", "w") as f:
    for k, v in sorted(S.items()):
        nm = "".join(c for c in tex_name(k) if c.isalpha()); assert nm not in names, (k, names.get(nm)); names[nm] = k
        f.write(f"\\newcommand{{\\N{nm}}}{{{v}}}\n")
json.dump(S, open(f"{RES}/summary.json", "w"), indent=1)
print("cells", len(cells), "macros", len(S))
