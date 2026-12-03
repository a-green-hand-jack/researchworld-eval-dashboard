"""Aggregate Brief rev. 8 runs: E19 (H19 audit-and-select, 42 synthetic cells), E19r (CIFAR-10H, county votes), and the post hoc C_rel from results/r8_closure.csv.
Usage: aggregate_r9.py [expect]     'expect' only writes results/r9_h19c_expect.csv (before any verdict is read); no argument runs everything.
Definitions: results/h19_protocol.md (v2, section 6). Intervals: replicate bootstrap B = 500 (cells independent; within a cell, replicates are resampled within each half,
jointly for all methods, and the hindsight-best candidate is re-chosen in each draw); H19e: 't' over splits and 'boot' = mean +- 1.96 mean within-split test-item bootstrap SD."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy import stats

RAW, OUT = os.environ.get("R9_RAW", "results/raw"), os.environ.get("R9_OUT", "results")
B = 500
CANDS = ["E-none", "E-rs", "E-mq", "E-mpn", "H-none", "H-mq", "E-mcls"]
MATCHED = [c + "|m" for c in CANDS]
EXTRA = ["H-rs", "E-rq", "GCC", "kNN", "ilr-ell", "E-orc"]
ALLM = CANDS + ["H-rs"] + ["E-rq", "GCC", "kNN", "ilr-ell", "E-orc"]
ALLM = ALLM + [m + "|m" for m in ALLM]
FAMS = ["gp35", "gp65", "hadd2", "hln4", "cdir4", "hmix4", "hmix5"]
GONLY = ["gp35", "gp65"]
SFAM = ["hadd2", "hln4", "cdir4", "hmix4", "hmix5"]
NVS = (500, 1000, 2000)
CELL = ["family", "K", "tv"]
OUTC = ["exc_rand", "exc_hold2"]
METRICS = ["cov", "logvol", "vol_ok", "exc_rand", "exc_hold2", "exc_unseen", "exc_rand_max", "exc_pool60", "exc_cls", "exc_min", "exc_ent", "exc_sel",
           "mv_lam", "mv_cov", "mv_exc_rand", "mv_exc_hold2", "mv_exc_unseen"]


def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return (np.nan, np.nan, np.nan)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x)); h = stats.t.ppf(0.975, len(x) - 1) * se
    return m, m - h, m + h


def load(pattern):
    fs = sorted(glob.glob(pattern))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def poisson_binomial_ge(p, k):
    pm = np.array([1.0])
    for q in p:
        pm = np.convolve(pm, [1 - q, q])
    return float(pm[k:].sum())


def load_syn():
    raw = load(f"{RAW}/e19_*_K*_tv*.csv.gz")
    if raw.empty:
        return raw
    raw = raw.drop_duplicates(CELL + ["rep", "method"])
    return raw


def expect(raw, rng):
    """Expected number of G-only cells passing H19c under validation-bootstrap noise alone (written before the verdict is read)."""
    rows = []
    for key, g in raw[raw.family.isin(GONLY)].groupby(CELL):
        r = g[g.method == "RULE1000"].set_index("rep").sort_index()
        pv = g[g.method.isin(CANDS)].pivot(index="rep", columns="method", values="exc_rand").loc[r.index]
        diff = pv[CANDS].values - pv[["E-none"]].values                       # (R, 7): exc_rand(c) - exc_rand(E-none)
        pr = r[[f"bfreq_{c}" for c in CANDS]].values; pr = pr / pr.sum(1, keepdims=True)
        cum = pr.cumsum(1); D = []
        for _ in range(500):
            u = rng.random(len(r))[:, None]
            ch = (u > cum).sum(1).clip(0, len(CANDS) - 1)
            D.append(diff[np.arange(len(r)), ch].mean())
        D = np.array(D)
        rows.append(dict(family=key[0], K=key[1], tv=key[2], R=len(r), p_pass=float((D <= 0.01).mean()), bs_mean=D.mean(), bs_sd=D.std(ddof=1),
                         mean_bfreq_E_none=float(pr[:, 0].mean())))
    t = pd.DataFrame(rows)
    if t.empty:
        return t
    ex = t.p_pass.sum(); p10 = poisson_binomial_ge(t.p_pass.values, 10)
    t["expected_pass_count"] = ex; t["P_at_least_10"] = p10; t["n_cells"] = len(t); t["decidable"] = bool(ex >= 10)
    t.to_csv(f"{OUT}/r9_h19c_expect.csv", index=False)
    print(f"H19c expectation: {ex:.2f} of {len(t)} cells; P(>=10) = {p10:.3f}; decidable = {ex >= 10}")
    return t


def regret_arrays(piv, perm):
    """piv: reps x methods (DataFrame of one outcome). perm: permutation of row positions. Returns dict method -> (split-half regret, plain regret)."""
    n = len(piv); h = n // 2
    a, b = perm[:h], perm[h:]
    X = piv.values; cols = list(piv.columns); ci = [cols.index(c) for c in CANDS]
    out = np.zeros(len(cols))
    for s, e in ((a, b), (b, a)):
        best = ci[int(np.argmin(X[s][:, ci].mean(0)))]
        out += X[e].mean(0) - X[e][:, best].mean()
    out /= 2
    plain = X.mean(0) - X[:, ci].mean(0).min()
    return dict(zip(cols, out)), dict(zip(cols, plain))


def boot_regret(piv, perm, rng):
    n = len(piv); h = n // 2
    a, b = perm[:h], perm[h:]
    X = piv.values; cols = list(piv.columns); ci = [cols.index(c) for c in CANDS]
    out = np.zeros(len(cols))
    for s, e in ((a, b), (b, a)):
        s = s[rng.integers(0, len(s), len(s))]; e = e[rng.integers(0, len(e), len(e))]
        best = ci[int(np.argmin(X[s][:, ci].mean(0)))]
        out += X[e].mean(0) - X[e][:, best].mean()
    return out / 2


def synthetic(raw, rng, t_exp):
    cells = raw.groupby(CELL).rep.nunique()
    print("cells:", len(cells), "replicates per cell: min", cells.min(), "max", cells.max())
    # ---------- per-cell method table (all methods, all cells)
    rows = []
    for key, g in raw.groupby(CELL + ["method"]):
        d = dict(zip(CELL + ["method"], key)); d["R"] = g.rep.nunique()
        for c in METRICS:
            if c in g and g[c].notna().any():
                m, lo, hi = tci(g[c]); d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
        d["mv_missing"] = float(g.mv_lam.isna().mean()) if "mv_lam" in g else np.nan
        rows.append(d)
    tab = pd.DataFrame(rows); tab.to_csv(f"{OUT}/r9_cells.csv", index=False)
    # ---------- informative cells
    inf = []
    for key, g in raw[raw.family.isin(SFAM)].groupby(CELL):
        orc = g[g.method == "E-orc"].exc_rand.mean(); non = g[g.method == "E-none"].exc_rand.mean()
        inf.append(dict(family=key[0], K=key[1], tv=key[2], exc_rand_orc=orc, exc_rand_none=non, informative=bool(orc <= 0.01 and non >= 0.02),
                        reason="" if (orc <= 0.01 and non >= 0.02) else ("oracle sigma above 0.01" if orc > 0.01 else "E-none below 0.02")))
    inf = pd.DataFrame(inf); inf.to_csv(f"{OUT}/r9_informative.csv", index=False)
    info_keys = [tuple(r) for r in inf[inf.informative][CELL].values]
    print("informative cells:", len(info_keys), "of", len(inf))
    # ---------- choice frequencies and the rule's validity
    ch = []
    for key, g in raw[raw.method.str.startswith("RULE")].groupby(CELL + ["method"]):
        d = dict(zip(CELL + ["method"], key)); d["R"] = len(g)
        for i, c in enumerate(CANDS):
            d[f"freq_{c}"] = float((g.choice == i).mean()); d[f"bfreq_{c}"] = float(g[f"bfreq_{c}"].mean())
        d["freq_fallback"] = float(((g.choice == 0) & (g.cs_raw != 0)).mean())
        d["freq_raw_argmin_Enone"] = float((g.cs_raw == 0).mean())
        d["se_sel_mean"] = float(g.se_sel.mean()); d["d_sel_mean"] = float(g.d_sel.mean()); d["corr_dir_sel"] = float(g.corr_dir_sel.mean())
        d["cov"] = float(g["cov"].mean()); d["exc_rand"] = float(g.exc_rand.mean())
        ch.append(d)
    pd.DataFrame(ch).to_csv(f"{OUT}/r9_choice.csv", index=False)
    # ---------- split-half regret per cell and bootstrap
    P = {o: {} for o in OUTC}
    keys = sorted(raw.groupby(CELL).groups)
    methods = ALLM + ["RULE500", "RULE1000", "RULE2000"]
    for k in keys:
        g = raw[(raw.family == k[0]) & (raw.K == k[1]) & (raw.tv == k[2])]
        for o in OUTC:
            P[o][k] = g.pivot(index="rep", columns="method", values=o).reindex(columns=methods).sort_index()
    perms = {k: np.random.default_rng(19019).permutation(len(P["exc_rand"][k])) for k in keys}
    R0 = {}; plain = {}
    for o in OUTC:
        R0[o] = {}; plain[o] = {}
        for k in keys:
            R0[o][k], plain[o][k] = regret_arrays(P[o][k], perms[k])
    # the same replicate draws are used for both outcomes
    bs = {o: {k: [] for k in keys} for o in OUTC}
    for _ in range(B):
        for k in keys:
            st = rng.bit_generator.state
            for o in OUTC:
                rng.bit_generator.state = st
                bs[o][k].append(boot_regret(P[o][k], perms[k], rng))
    for o in OUTC:
        for k in keys:
            bs[o][k] = np.array(bs[o][k])                                                 # (B, methods)
    reg_rows, summ = [], []
    for o in OUTC:
        for k in keys:
            reg_rows.append(dict(outcome=o, family=k[0], K=k[1], tv=k[2], informative=bool(k in info_keys), **{m: R0[o][k][m] for m in methods},
                                 **{f"plain_{m}": plain[o][k][m] for m in methods}))
        for grp, sel in (("informative", info_keys), ("all S cells", [k for k in keys if k[0] in SFAM]), ("G-only", [k for k in keys if k[0] in GONLY])):
            if not sel:
                continue
            ix = [keys.index(k) for k in sel]
            M = {m: np.array([R0[o][keys[i]][m] for i in ix]) for m in methods}
            PL = {m: np.array([plain[o][keys[i]][m] for i in ix]) for m in methods}
            BS = {m: np.stack([bs[o][keys[i]][:, methods.index(m)] for i in ix], axis=1) for m in methods}          # (B, cells)
            for m in methods:
                if np.isnan(M[m]).all():
                    continue
                mean = BS[m].mean(1)
                d = dict(outcome=o, group=grp, method=m, n_cells=len(ix), R_mean=M[m].mean(), R_mean_lo=np.percentile(mean, 2.5), R_mean_hi=np.percentile(mean, 97.5),
                         R_max=M[m].max(), R_max_cell=str(sel[int(M[m].argmax())]), R_plain_mean=PL[m].mean())
                dd = M[m] - M["RULE1000"]; db = (BS[m] - BS["RULE1000"]).mean(1)
                d.update(diff_vs_rule=dd.mean(), diff_lo=np.percentile(db, 2.5), diff_hi=np.percentile(db, 97.5))
                summ.append(d)
    pd.DataFrame(reg_rows).to_csv(f"{OUT}/r9_regret_cells.csv", index=False)
    summ = pd.DataFrame(summ); summ.to_csv(f"{OUT}/r9_regret_summary.csv", index=False)
    # ---------- verdicts
    ver = []
    S = summ[summ.group == "informative"]
    enough = len(info_keys) >= 12
    a_ok = {}; b_ok = {}; a_txt = []; b_txt = []
    for o in OUTC:
        r = S[(S.outcome == o) & (S.method == "RULE1000")].iloc[0]
        a_ok[o] = bool(r.R_mean <= 0.01 and r.R_max <= 0.04 and r.R_mean_hi <= 0.01)
        a_txt.append(f"{o}: R_mean {r.R_mean:.4f} ({r.R_mean_lo:.4f} to {r.R_mean_hi:.4f}), R_max {r.R_max:.4f} [{r.R_max_cell}]")
        fx = S[(S.outcome == o) & (S.method.isin(MATCHED))].sort_values("R_mean")
        c = fx.iloc[0]
        b_ok[o] = bool(c.diff_lo > 0 and c.diff_vs_rule >= max(0.005, 0.25 * c.R_mean))
        b_txt.append(f"{o}: c = {c.method} (R_mean {c.R_mean:.4f}); R(c)-R(rule) {c.diff_vs_rule:.4f} ({c.diff_lo:.4f} to {c.diff_hi:.4f}); margin {max(0.005, 0.25 * c.R_mean):.4f}")
    ver.append(dict(h="H19a", n_cells=len(info_keys), value="; ".join(a_txt), passed=("not testable (<12 informative cells)" if not enough else bool(all(a_ok.values())))))
    ver.append(dict(h="H19b", n_cells=len(info_keys), value="; ".join(b_txt), passed=("not testable (<12 informative cells)" if not enough else bool(all(b_ok.values())))))
    # H19c
    cc, covs = [], []
    cdf = []
    for k in keys:
        pv = P["exc_rand"][k]
        d = float((pv["RULE1000"] - pv["E-none"]).mean())
        cv_ = raw[(raw.family == k[0]) & (raw.K == k[1]) & (raw.tv == k[2]) & (raw.method == "RULE1000")]["cov"].mean()
        covs.append(cv_)
        cdf.append(dict(family=k[0], K=k[1], tv=k[2], d_rule_minus_none=d, rule_cov=cv_, d_rs_minus_mq_unseen=np.nan))
        if k[0] in GONLY:
            cc.append(d)
    k_ok = int(sum(c <= 0.01 for c in cc)); covs = np.array(covs)
    dec = bool(t_exp is not None and not t_exp.empty and t_exp.expected_pass_count.iloc[0] >= 10)
    exs = "" if t_exp is None or t_exp.empty else f"; expected pass count from validation-bootstrap noise {t_exp.expected_pass_count.iloc[0]:.2f}, P(>=10) {t_exp.P_at_least_10.iloc[0]:.3f}"
    pass_c = bool(len(cc) == 12 and k_ok >= 10 and covs.min() >= 0.88 and covs.max() <= 0.92)
    ver.append(dict(h="H19c", n_cells=len(keys), value=f"G-only cells with exc_rand(rule)-exc_rand(E-none) <= 0.01: {k_ok}/{len(cc)} (max {max(cc) if cc else np.nan:.4f}); rule coverage {covs.min():.4f} to {covs.max():.4f} over {len(keys)} cells{exs}",
                    passed=(pass_c if dec else f"not decidable at n_val = 1000 (expectation < 10); observed {'pass' if pass_c else 'fail'}")))
    # H19d
    dd, dk = [], []
    cdf = pd.DataFrame(cdf)
    for k in keys:
        if k[0] in ("hmix4", "hmix5"):
            g = raw[(raw.family == k[0]) & (raw.K == k[1]) & (raw.tv == k[2])].pivot(index="rep", columns="method", values="exc_unseen")
            v = float((g["E-rs"] - g["E-mq"]).mean())
            cdf.loc[(cdf.family == k[0]) & (cdf.K == k[1]) & (cdf.tv == k[2]), "d_rs_minus_mq_unseen"] = v
            if k[1] == 10:
                dd.append(v)
    k_ok = int(sum(v >= 0.02 for v in dd)); lo, hi = wilson(k_ok, len(dd)) if dd else (np.nan, np.nan)
    ver.append(dict(h="H19d", n_cells=len(dd), value=f"K=10 hmix4/hmix5 cells with exc_unseen(E-rs)-exc_unseen(E-mq) >= 0.02: {k_ok}/{len(dd)} (Wilson {lo:.2f}-{hi:.2f}); diffs " + ", ".join(f"{v:.3f}" for v in dd),
                    passed=bool(len(dd) == 6 and k_ok >= 5)))
    cdf.to_csv(f"{OUT}/r9_h19cd_cells.csv", index=False)
    pd.DataFrame(ver).to_csv(f"{OUT}/r9_h19_verdicts.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 400):
        print(pd.DataFrame(ver).to_string())
    # ---------- method summaries over cell groups (descriptive)
    ms = []
    for grp, sel in (("informative", info_keys), ("all S cells", [k for k in keys if k[0] in SFAM]), ("G-only", [k for k in keys if k[0] in GONLY]), ("all 42", keys)):
        if not sel:
            continue
        t = tab.merge(pd.DataFrame(sel, columns=CELL), on=CELL)
        e0 = t[t.method == "E-none"].set_index(CELL).logvol
        t = t.join(e0.rename("logvol_none"), on=CELL); t["dlogvol"] = t.logvol - t.logvol_none
        for m, g in t.groupby("method"):
            ms.append(dict(group=grp, method=m, n_cells=len(g), cov=g["cov"].mean(), exc_rand=g.exc_rand.mean(), exc_hold2=g.exc_hold2.mean(), exc_unseen=g.exc_unseen.mean(), exc_sel=g.exc_sel.mean(),
                           logvol=g.logvol.mean(), dlogvol=g.dlogvol.mean(), n_flag_dlogvol=int((g.dlogvol.abs() > 0.3).sum()), vol_ok=g.vol_ok.mean(),
                           mv_exc_rand=g.mv_exc_rand.mean(), mv_missing=g.mv_missing.mean()))
    pd.DataFrame(ms).to_csv(f"{OUT}/r9_methods_summary.csv", index=False)
    # ---------- H-rs arm on the 12 hmix cells
    hr = []
    for k in keys:
        if k[0] in ("hmix4", "hmix5"):
            g = tab[(tab.family == k[0]) & (tab.K == k[1]) & (tab.tv == k[2])].set_index("method")
            hr.append(dict(family=k[0], K=k[1], tv=k[2], **{f"{o}_{m}": g.loc[m, o] for o in ("exc_unseen", "exc_rand", "logvol") for m in ("E-none", "E-rs", "E-mq", "H-rs", "H-mq")}))
    pd.DataFrame(hr).to_csv(f"{OUT}/r9_hrs_arm.csv", index=False)
    # ---------- n_val sweep (hmix4/hmix5/hadd2 cells (3 families x K x TV = 18)) and the gap at matched volume
    sw = []
    ks12 = [k for k in keys if k[0] in ("hmix4", "hmix5", "hadd2")]
    for o in OUTC:
        for grp, sel in (("18 cells hmix4/hmix5/hadd2", ks12), ("informative among them", [k for k in ks12 if k in info_keys])):
            if not sel:
                continue
            for nv in NVS:
                col = f"RULE{nv}"
                Rr = np.array([R0[o][k][col] for k in sel])
                sw.append(dict(outcome=o, cells=grp, nv=nv, n_cells=len(sel), R_mean=Rr.mean(), R_max=Rr.max(),
                               diff_vs_best_matched_fixed=np.nan))
    sw = pd.DataFrame(sw)
    mvr = []
    for nv in NVS:
        col = f"RULE{nv}"
        for key in ks12:
            g = raw[(raw.family == key[0]) & (raw.K == key[1]) & (raw.tv == key[2])]
            rl = g[g.method == col]; no = g[g.method == "E-none"].set_index("rep")
            rl = rl.set_index("rep")
            dlv = float((rl.logvol - no.logvol).mean())
            row = dict(nv=nv, family=key[0], K=key[1], tv=key[2], dlogvol_rule_vs_none=dlv, flagged=bool(abs(dlv) > 0.3), mv_exc_rand_rule=rl.mv_exc_rand.mean(), mv_exc_rand_none=no.mv_exc_rand.mean(),
                       exc_rand_rule=rl.exc_rand.mean(), exc_rand_none=no.exc_rand.mean(), mv_lam_rule=rl.mv_lam.mean(), mv_cov_rule=rl.mv_cov.mean(), mv_missing_rule=float(rl.mv_lam.isna().mean()))
            for m in ("E-rs|m", "E-mq|m", "E-none|m", "E-rq|m", "GCC|m"):
                gm = g[g.method == m].set_index("rep")
                row[f"mv_exc_rand_{m}"] = gm.mv_exc_rand.mean(); row[f"dlogvol_{m}"] = float((gm.logvol - no.logvol).mean())
            mvr.append(row)
    mvr = pd.DataFrame(mvr); mvr.to_csv(f"{OUT}/r9_matched_volume_cells.csv", index=False)
    mrows = []
    for nv in NVS:
        t = mvr[mvr.nv == nv]; fl = t[t.flagged]
        mrows.append(dict(nv=nv, n_cells=len(t), n_flagged=len(fl), mv_gap_rule_minus_none_flagged=(fl.mv_exc_rand_rule - fl.mv_exc_rand_none).mean() if len(fl) else np.nan,
                          mv_gap_rule_minus_none_all=(t.mv_exc_rand_rule - t.mv_exc_rand_none).mean(),
                          raw_gap_rule_minus_none_flagged=(fl.exc_rand_rule - fl.exc_rand_none).mean() if len(fl) else np.nan,
                          raw_gap_rule_minus_none_all=(t.exc_rand_rule - t.exc_rand_none).mean(), mv_missing=t.mv_missing_rule.mean()))
    sw = sw.merge(pd.DataFrame(mrows), on="nv", how="left", suffixes=("", "_mv"))
    sw.drop(columns=["diff_vs_best_matched_fixed"]).to_csv(f"{OUT}/r9_nval_sweep.csv", index=False)
    print(pd.DataFrame(mrows).round(4).to_string())
    return keys


def c_rel():
    """post hoc C_rel = (exc_none - exc_repair) / (exc_none - exc_orc) per cell, from results/r8_closure.csv (no new runs; the oracle is the 'orc' repair row)."""
    d = pd.read_csv("results/r8_closure.csv")
    key = ["src", "family", "K", "tv"]
    orc = d[d.repair == "orc"].set_index(key).exc_repair.rename("exc_orc")
    t = d[d.repair != "orc"].join(orc, on=key)
    t["denom"] = t.exc_none - t.exc_orc
    t["C_rel"] = (t.exc_none - t.exc_repair) / t.denom
    t["denom_small"] = t.denom < 0.02
    t.to_csv(f"{OUT}/r9_crel.csv", index=False)
    s = t.groupby(["src", "repair"]).agg(n=("C", "size"), C_median=("C", "median"), C_rel_median=("C_rel", "median"), C_rel_min=("C_rel", "min"), C_rel_max=("C_rel", "max"), n_denom_small=("denom_small", "sum")).reset_index()
    s.to_csv(f"{OUT}/r9_crel_summary.csv", index=False)
    print(s[s.repair.isin(["rs_gb", "mq_gb", "rs_poly", "mpn"])].round(3).to_string())


def real(rng):
    out = []
    for setting in ("c10h_i", "c10h_ii", "county"):
        raw = load(f"{RAW}/e19r_{setting}.c*.csv.gz")
        if raw.empty:
            continue
        raw = raw.drop_duplicates(["split", "method"])
        ns = raw.split.nunique()
        for m, g in raw.groupby("method"):
            d = dict(setting=setting, method=m, n_splits=ns)
            for c in METRICS:
                if c in g and g[c].notna().any():
                    mm, lo, hi = tci(g[c]); d[c] = mm; d[c + "_lo"] = lo; d[c + "_hi"] = hi
            if m.startswith("RULE"):
                for i, c in enumerate(CANDS):
                    d[f"freq_{c}"] = float((g.choice == i).mean())
                d["freq_fallback"] = float(((g.choice == 0) & (g.cs_raw != 0)).mean()); d["corr_dir_sel"] = float(g.corr_dir_sel.mean())
            out.append(d)
    t = pd.DataFrame(out)
    if t.empty:
        print("no real-data files"); return
    t.to_csv(f"{OUT}/r9_real_cells.csv", index=False)
    ver = []
    for setting in t.setting.unique():
        raw = load(f"{RAW}/e19r_{setting}.c*.csv.gz").drop_duplicates(["split", "method"])
        pv = raw.pivot(index="split", columns="method", values="exc_rand")
        mc = pv[CANDS].mean(); cb = mc.idxmin()
        rule = [c for c in pv.columns if c.startswith("RULE")][0]
        d = pv[rule] - pv[cb]; m, lo, hi = tci(d)
        bsd = raw[raw.method == rule][f"bsd_vs_{cb}"].mean()
        mm = pv[MATCHED].mean(); cm = mm.idxmin()
        ver.append(dict(setting=setting, n_splits=len(pv), best_fixed=cb, best_fixed_mean=mc.min(), rule_mean=pv[rule].mean(), diff_rule_minus_best=m, diff_t_lo=lo, diff_t_hi=hi, boot_sd=bsd,
                        diff_boot_lo=m - 1.96 * bsd, diff_boot_hi=m + 1.96 * bsd, within_0p01_point=bool(pv[rule].mean() <= mc.min() + 0.01),
                        within_0p01_t_upper=bool(hi <= 0.01), within_0p01_boot_upper=bool(m + 1.96 * bsd <= 0.01), candidate_spread=mc.max() - mc.min(), uninformative=bool(mc.max() - mc.min() <= 0.01),
                        best_matched=cm, best_matched_mean=mm.min(), rule_minus_best_matched=pv[rule].mean() - mm.min(),
                        **{f"mean_{c}": mc[c] for c in CANDS}, **{f"mean_{c}": mm[c] for c in MATCHED}))
    v = pd.DataFrame(ver); v.to_csv(f"{OUT}/r9_h19e.csv", index=False)
    print(v.round(4).T.to_string())
    best = list(v.best_fixed)
    print("best fixed per setting:", dict(zip(v.setting, best)), "| not all the same:", len(set(best)) > 1 if len(best) == 3 else "incomplete")


if __name__ == "__main__":
    rng = np.random.default_rng(19)
    raw = load_syn()
    t_exp = None
    if not raw.empty:
        t_exp = expect(raw, np.random.default_rng(1919))
    if len(sys.argv) > 1 and sys.argv[1] == "expect":
        sys.exit(0)
    if not raw.empty:
        synthetic(raw, rng, t_exp)
    c_rel()
    real(rng)
