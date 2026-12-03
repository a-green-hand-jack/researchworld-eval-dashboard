"""Aggregate Brief rev. 9 runs: E20 (H20, 30 synthetic cells), E20r (MovieLens-25M) and the post hoc re-report of the three H19e settings with D = E-rq.
Usage: aggregate_r10.py           writes results/r10_*.csv and prints the verdicts. Definitions: results/h20_protocol.md (section 4).
Intervals: replicate bootstrap B = 500 (cells independent; within a cell replicates are resampled jointly for all methods; for the split-half regret within each half and the
hindsight-best comparator re-chosen in each draw); real data: 't' over splits, 'boot' = mean +- 1.96 x the mean within-split test-item bootstrap SD."""
import glob, os, sys
import numpy as np, pandas as pd
from scipy import stats

RAW, OUT = os.environ.get("R10_RAW", "results/raw"), os.environ.get("R10_OUT", "results")
B = 500
D = "E-rq"
H19C = ["E-none", "E-rs", "E-mq", "E-mpn", "H-none", "H-mq", "E-mcls"]
HS = {"primary": ["E-none", "E-mq", "GCC", "RULE1000", D], "matched": ["E-none|m", "E-mq|m", "GCC|m", "RULE1000", D + "|m"], "h19set": H19C}
CELL = ["part", "family", "K", "tv"]
OUTC = ["exc_rand", "exc_hold2"]
METRICS = ["cov", "logvol", "vol_ok", "exc_rand", "exc_rand10", "exc_hold2", "exc_unseen", "exc_sel", "mv_lam", "mv_cov", "mv_exc_rand", "mv_exc_hold2", "mv_exc_unseen"]
BASEM = H19C + ["H-rs", "E-rq", "GCC", "kNN", "ilr-ell", "E-orc"]
ALLM = BASEM + [m + "|m" for m in BASEM] + ["RULE1000"]
MAIN5 = ["E-none", "E-mq", "GCC", "RULE1000", D]


def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return (np.nan, np.nan, np.nan)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x)); h = stats.t.ppf(0.975, len(x) - 1) * se
    return m, m - h, m + h


def load(pattern):
    fs = sorted(glob.glob(pattern))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def load_syn():
    raw = load(f"{RAW}/e20_*_c*.csv.gz")
    if raw.empty:
        return raw
    raw = raw.drop_duplicates(CELL + ["rep", "method"]).copy()
    b2 = raw.part == "B2"                                  # B2: primary exc_rand = the three-coordinate directions (stored exc_rand2), the ten-direction one is exc_rand10
    raw["exc_rand10"] = np.where(b2, raw.exc_rand, np.nan)
    if b2.any():
        raw.loc[b2, "exc_rand"] = raw.loc[b2, "exc_rand2"]
    if b2.any() and "mv_exc_rand2" in raw:
        raw.loc[b2, "mv_exc_rand"] = raw.loc[b2, "mv_exc_rand2"]
    return raw


def regret_arrays(piv, perm, hs):
    n = len(piv); h = n // 2
    a, b = perm[:h], perm[h:]
    X = piv.values; cols = list(piv.columns); ci = [cols.index(c) for c in hs]
    out = np.zeros(len(cols))
    for s, e in ((a, b), (b, a)):
        best = ci[int(np.argmin(X[s][:, ci].mean(0)))]
        out += X[e].mean(0) - X[e][:, best].mean()
    return dict(zip(cols, out / 2))


def boot_regret(piv, perm, hs, rng):
    n = len(piv); h = n // 2
    a, b = perm[:h], perm[h:]
    X = piv.values; cols = list(piv.columns); ci = [cols.index(c) for c in hs]
    out = np.zeros(len(cols))
    for s, e in ((a, b), (b, a)):
        s = s[rng.integers(0, len(s), len(s))]; e = e[rng.integers(0, len(e), len(e))]
        best = ci[int(np.argmin(X[s][:, ci].mean(0)))]
        out += X[e].mean(0) - X[e][:, best].mean()
    return out / 2


def bootmean(vals, rng):
    """vals: list (cells) of per-replicate arrays (same index across the arrays of a cell); returns the B bootstrap means of the cell-mean of the per-cell means."""
    out = np.zeros(B)
    for v in vals:
        idx = rng.integers(0, len(v), (B, len(v)))
        out += v[idx].mean(1)
    return out / len(vals)


def synthetic(raw, rng):
    cells = raw.groupby(CELL).rep.nunique()
    print("cells:", len(cells), "replicates per cell: min", cells.min(), "max", cells.max())
    rows = []
    for key, g in raw.groupby(CELL + ["method"]):
        d = dict(zip(CELL + ["method"], key)); d["R"] = g.rep.nunique()
        for c in METRICS:
            if c in g and g[c].notna().any():
                m, lo, hi = tci(g[c]); d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
        d["mv_missing"] = float(g.mv_lam.isna().mean()) if "mv_lam" in g else np.nan
        rows.append(d)
    tab = pd.DataFrame(rows); tab.to_csv(f"{OUT}/r10_cells.csv", index=False)
    keys = sorted(raw.groupby(CELL).groups)
    # ---- informative cells
    inf = []
    for k in keys:
        g = raw[(raw.part == k[0]) & (raw.family == k[1]) & (raw.K == k[2]) & (raw.tv == k[3])]
        orc = g[g.method == "E-orc"].exc_rand.mean(); non = g[g.method == "E-none"].exc_rand.mean()
        ok = bool(orc <= 0.01 and non >= 0.02) or bool(os.environ.get("R10_TEST_ALL_INFORMATIVE"))   # the env switch is for testing the code on partial output only
        d = dict(zip(CELL, k), exc_rand_orc=orc, exc_rand_none=non, informative=ok, reason="" if ok else ("oracle sigma above 0.01" if orc > 0.01 else "E-none below 0.02"))
        if k[0] == "B2":
            d["exc_rand10_none"] = g[g.method == "E-none"].exc_rand10.mean(); d["exc_rand10_orc"] = g[g.method == "E-orc"].exc_rand10.mean()
        inf.append(d)
    inf = pd.DataFrame(inf); inf.to_csv(f"{OUT}/r10_informative.csv", index=False)
    info = [tuple(r) for r in inf[inf.informative][CELL].values]
    print("informative cells:", len(info), "of", len(inf), "| by part:", {p: sum(k[0] == p for k in info) for p in ("A", "B1", "B2", "B3")})
    # ---- pivots, regrets
    methods = ALLM
    P = {o: {} for o in OUTC}
    for k in keys:
        g = raw[(raw.part == k[0]) & (raw.family == k[1]) & (raw.K == k[2]) & (raw.tv == k[3])]
        for o in OUTC:
            P[o][k] = g.pivot(index="rep", columns="method", values=o).reindex(columns=methods).sort_index()
    perms = {k: np.random.default_rng(19020).permutation(len(P["exc_rand"][k])) for k in keys}
    R0 = {(v, o): {k: regret_arrays(P[o][k], perms[k], HS[v]) for k in keys} for v in HS for o in OUTC}
    bs = {(v, o): {k: [] for k in keys} for v in HS for o in OUTC}
    for _ in range(B):
        for k in keys:
            st = rng.bit_generator.state
            for v in HS:
                for o in OUTC:
                    rng.bit_generator.state = st
                    bs[(v, o)][k].append(boot_regret(P[o][k], perms[k], HS[v], rng))
    for key in bs:
        for k in keys:
            bs[key][k] = np.array(bs[key][k])
    groups = {"informative": info, "A": [k for k in info if k[0] == "A"], "B": [k for k in info if k[0] != "A"], "B1": [k for k in info if k[0] == "B1"],
              "B2": [k for k in info if k[0] == "B2"], "B3": [k for k in info if k[0] == "B3"], "B1+B2": [k for k in info if k[0] in ("B1", "B2")], "all 30": keys}
    reg_rows, summ = [], []
    for (v, o), R in R0.items():
        for k in keys:
            reg_rows.append(dict(variant=v, outcome=o, **dict(zip(CELL, k)), informative=bool(k in info), **{m: R[k][m] for m in methods}))
        for grp, sel in groups.items():
            if not sel:
                continue
            ix = [keys.index(k) for k in sel]
            for m in [D, D + "|m", "E-none", "E-mq", "GCC", "RULE1000", "E-none|m", "E-mq|m", "GCC|m", "E-orc"]:
                M = np.array([R[keys[i]][m] for i in ix])
                if np.isnan(M).all():
                    continue
                BS = np.stack([bs[(v, o)][keys[i]][:, methods.index(m)] for i in ix], axis=1)
                mean = BS.mean(1)
                summ.append(dict(variant=v, outcome=o, group=grp, method=m, n_cells=len(ix), R_mean=M.mean(), R_mean_lo=np.percentile(mean, 2.5), R_mean_hi=np.percentile(mean, 97.5),
                                 R_max=M.max(), R_max_cell=str(sel[int(M.argmax())])))
    pd.DataFrame(reg_rows).to_csv(f"{OUT}/r10_regret_cells.csv", index=False)
    summ = pd.DataFrame(summ); summ.to_csv(f"{OUT}/r10_regret_summary.csv", index=False)
    # ---- H20a
    ver = []

    def h20a(grp, ncov_keys):
        out, ok = [], True
        for o in OUTC:
            r = summ[(summ.variant == "primary") & (summ.outcome == o) & (summ.group == grp) & (summ.method == D)]
            if r.empty:
                return "no informative cells", None
            r = r.iloc[0]
            p = bool(r.R_mean <= 0.01 and r.R_max <= 0.04 and r.R_mean_hi <= 0.01); ok &= p
            out.append(f"{o}: R_mean {r.R_mean:.4f} ({r.R_mean_lo:.4f} to {r.R_mean_hi:.4f}), R_max {r.R_max:.4f} [{r.R_max_cell}]" + ("" if p else " FAIL"))
        cv = np.array([tab[(tab.part == k[0]) & (tab.family == k[1]) & (tab.K == k[2]) & (tab.tv == k[3]) & (tab.method == D)]["cov"].iloc[0] for k in ncov_keys])
        pc = bool(cv.min() >= 0.88 and cv.max() <= 0.92); ok &= pc
        out.append(f"coverage of D {cv.min():.4f} to {cv.max():.4f} over {len(cv)} cells" + ("" if pc else " FAIL"))
        return "; ".join(out), bool(ok)
    enough = len(info) >= 12
    for tag, grp, cov_keys in (("H20a (all informative A+B cells; coverage all 30)", "informative", keys), ("H20a part A only (coverage 18 A cells)", "A", [k for k in keys if k[0] == "A"]),
                               ("H20a part B only (coverage 12 B cells)", "B", [k for k in keys if k[0] != "A"])):
        txt, ok = h20a(grp, cov_keys)
        ver.append(dict(h=tag, n_cells=len(groups[grp]), value=txt, passed=(ok if (enough or grp != "informative") else "not testable (<12 informative cells)")))
    # ---- H20b, H20c: paired differences with replicate-bootstrap CI over informative cells
    def paired(a, b, o, sel, matched_b=None):
        vals = [(P[o][k][a] - P[o][k][b]).values for k in sel]
        pt = float(np.mean([v.mean() for v in vals])); bm = bootmean(vals, rng)
        return pt, float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))
    pair_rows = []
    for grp in ("informative", "A", "B"):
        sel = groups[grp]
        if not sel:
            continue
        for o in OUTC:
            for a, b in (("E-none", D), ("E-mq", D), ("E-mq|m", D), ("E-none", "E-mq"), ("GCC", D), ("RULE1000", D), ("E-none|m", D + "|m"), ("E-mq|m", D + "|m"), ("GCC|m", D + "|m")):
                pt, lo, hi = paired(a, b, o, sel)
                pair_rows.append(dict(group=grp, outcome=o, a=a, b=b, n_cells=len(sel), diff_a_minus_b=pt, lo=lo, hi=hi))
    pr = pd.DataFrame(pair_rows); pr.to_csv(f"{OUT}/r10_pairs.csv", index=False)
    g = lambda grp, o, a, b: pr[(pr.group == grp) & (pr.outcome == o) & (pr.a == a) & (pr.b == b)].iloc[0]
    if info:
        rb, hb = g("informative", "exc_rand", "E-none", D), g("informative", "exc_hold2", "E-none", D)
        okb = bool(rb.lo > 0 and rb.diff_a_minus_b >= 0.02 and hb.diff_a_minus_b >= 0.005)
        ver.append(dict(h="H20b", n_cells=len(info), value=f"exc_rand(E-none)-exc_rand(D) {rb.diff_a_minus_b:.4f} ({rb.lo:.4f} to {rb.hi:.4f}); exc_hold2 {hb.diff_a_minus_b:.4f} ({hb.lo:.4f} to {hb.hi:.4f})",
                        passed=(okb if enough else "not testable (<12 informative cells)")))
        rc, rm = g("informative", "exc_rand", "E-mq", D), g("informative", "exc_rand", "E-mq|m", D)
        ver.append(dict(h="H20c", n_cells=len(info), value=f"exc_rand(E-mq)-exc_rand(D) {rc.diff_a_minus_b:.4f} ({rc.lo:.4f} to {rc.hi:.4f}); matched E-mq|m {rm.diff_a_minus_b:.4f} ({rm.lo:.4f} to {rm.hi:.4f})",
                        passed=(bool(rc.lo > -0.002) if enough else "not testable (<12 informative cells)"), matched_reading=bool(rm.lo > -0.002)))
    # ---- H20d
    rp = summ[(summ.variant == "primary") & (summ.outcome == "exc_rand") & (summ.method == D)].set_index("group")
    if len(groups["B1+B2"]) and len(groups["A"]):
        diff = rp.loc["B1+B2", "R_mean"] - rp.loc["A", "R_mean"]
        bsB = np.stack([bs[("primary", "exc_rand")][k][:, methods.index(D)] for k in groups["B1+B2"]], 1).mean(1)
        bsA = np.stack([bs[("primary", "exc_rand")][k][:, methods.index(D)] for k in groups["A"]], 1).mean(1)
        dd = bsB - bsA
        ver.append(dict(h="H20d(i)", n_cells=len(groups["B1+B2"]) + len(groups["A"]), value=f"mean regret of D (exc_rand): B1+B2 {rp.loc['B1+B2','R_mean']:.4f} ({len(groups['B1+B2'])} cells) vs A {rp.loc['A','R_mean']:.4f} ({len(groups['A'])} cells); difference {diff:.4f} (bootstrap {np.percentile(dd, 2.5):.4f} to {np.percentile(dd, 97.5):.4f})",
                        passed=bool(diff >= 0.003)))
    else:
        ver.append(dict(h="H20d(i)", n_cells=0, value="not testable (no informative cells in B1+B2 or A)", passed="not testable"))
    cl = []
    for k in [k for k in keys if k[0] == "B3"]:
        t = tab[(tab.part == k[0]) & (tab.family == k[1]) & (tab.K == k[2]) & (tab.tv == k[3])].set_index("method")
        den = t.loc["E-none", "exc_rand"] - t.loc["E-orc", "exc_rand"]
        num = t.loc["E-none", "exc_rand"] - t.loc[D, "exc_rand"]
        cl.append(dict(K=k[2], tv=k[3], exc_none=t.loc["E-none", "exc_rand"], exc_D=t.loc[D, "exc_rand"], exc_orc=t.loc["E-orc", "exc_rand"], denom=den, C=num / den if den > 0 else np.nan, informative=bool(den >= 0.01),
                       C_below_025=bool(den >= 0.01 and num / den < 0.25)))
    cl = pd.DataFrame(cl); cl.to_csv(f"{OUT}/r10_h20d_b3.csv", index=False)
    if len(cl):
        ninf = int(cl.informative.sum()); npass = int(cl.C_below_025.sum())
        ver.append(dict(h="H20d(ii)", n_cells=len(cl), value=f"B3 cells with closure < 0.25: {npass} of {len(cl)} ({ninf} informative); C = " + ", ".join(f"{c:.2f}" if np.isfinite(c) else "NA" for c in cl.C),
                        passed=(bool(npass >= 3) if ninf >= 3 else "not testable (< 3 informative B3 cells)")))
    vv = pd.DataFrame(ver); vv.to_csv(f"{OUT}/r10_h20_verdicts.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 500):
        print(vv.to_string())
    # ---- H20e: volume per cell, matched-volume gap, closure, validation audit
    vol = []
    for k in keys:
        g_ = raw[(raw.part == k[0]) & (raw.family == k[1]) & (raw.K == k[2]) & (raw.tv == k[3])]
        pv = lambda c: g_.pivot(index="rep", columns="method", values=c)
        lv, ex, mv = pv("logvol"), pv("exc_rand"), pv("mv_exc_rand")
        dl = (lv[D] - lv["E-none"]).dropna()
        m_, lo_, hi_ = tci(dl)
        vo = pv("vol_ok")
        row = dict(zip(CELL, k), informative=bool(k in info), dlogvol_D_vs_none=m_, dlogvol_lo=lo_, dlogvol_hi=hi_, dlogvol_sd=float(dl.std(ddof=1)), vol_ok_D=float(vo[D].mean()), vol_ok_none=float(vo["E-none"].mean()),
                   exc_rand_D=ex[D].mean(), exc_rand_none=ex["E-none"].mean(), exc_rand_mq=ex["E-mq"].mean(), exc_rand_GCC=ex["GCC"].mean(), exc_rand_rule=ex["RULE1000"].mean(), exc_rand_orc=ex["E-orc"].mean(),
                   mv_exc_rand_D=mv[D].mean(), mv_gap_D_vs_none=float((mv[D] - ex["E-none"]).mean()), raw_gap_D_vs_none=float((ex[D] - ex["E-none"]).mean()),
                   mv_gap_Dm_vs_none=float((mv[D + "|m"] - ex["E-none"]).mean()), mv_missing_D=float(g_[g_.method == D].mv_lam.isna().mean()), flagged=bool(abs(m_) > 0.3),
                   C_rel_D=float((ex["E-none"].mean() - ex[D].mean()) / (ex["E-none"].mean() - ex["E-orc"].mean())) if ex["E-none"].mean() - ex["E-orc"].mean() >= 0.02 else np.nan)
        for c in ("exc_hold2", "exc_unseen", "cov"):
            row[c + "_D"] = pv(c)[D].mean(); row[c + "_none"] = pv(c)["E-none"].mean()
        rl = g_[g_.method == "RULE1000"].set_index("rep")
        if "sval_E-rq" in rl and rl["sval_E-rq"].notna().any():
            a, b = rl["sval_E-rq"].values, ex[D].reindex(rl.index).values
            row["val_gap_corr_pearson"] = float(np.corrcoef(a, b)[0, 1]); row["val_gap_corr_spearman"] = float(stats.spearmanr(a, b)[0])
            row["val_gap_mean"] = float(a.mean()); row["val_gap_test_exc_rand_mean"] = float(b.mean())
        vol.append(row)
    vol = pd.DataFrame(vol); vol.to_csv(f"{OUT}/r10_volume_matched_audit_cells.csv", index=False)
    # pooled audit correlations
    aud = []
    for grp, sel in (("all 30", keys), ("informative", info)):
        if not sel:
            continue
        t = vol.merge(pd.DataFrame(sel, columns=CELL), on=CELL)
        cc = []
        for k in sel:
            g_ = raw[(raw.part == k[0]) & (raw.family == k[1]) & (raw.K == k[2]) & (raw.tv == k[3])]
            rl = g_[g_.method == "RULE1000"].set_index("rep"); ex = g_[g_.method == D].set_index("rep").exc_rand.reindex(rl.index)
            cc.append(pd.DataFrame(dict(a=rl["sval_E-rq"] - rl["sval_E-rq"].mean(), b=ex - ex.mean())))
        cc = pd.concat(cc)
        aud.append(dict(group=grp, n_cells=len(sel), pooled_within_cell_pearson=float(np.corrcoef(cc.a, cc.b)[0, 1]), pooled_within_cell_spearman=float(stats.spearmanr(cc.a, cc.b)[0]),
                        across_cell_means_pearson=float(np.corrcoef(t.val_gap_mean, t.val_gap_test_exc_rand_mean)[0, 1]), across_cell_means_spearman=float(stats.spearmanr(t.val_gap_mean, t.val_gap_test_exc_rand_mean)[0]),
                        median_within_cell_pearson=float(t.val_gap_corr_pearson.median())))
    pd.DataFrame(aud).to_csv(f"{OUT}/r10_val_audit.csv", index=False)
    print(pd.DataFrame(aud).round(3).to_string())
    # ---- method summaries
    ms = []
    for grp, sel in (("informative", info), ("all 30", keys), ("A", [k for k in keys if k[0] == "A"]), ("B", [k for k in keys if k[0] != "A"])):
        if not sel:
            continue
        t = tab.merge(pd.DataFrame(sel, columns=CELL), on=CELL)
        e0 = t[t.method == "E-none"].set_index(CELL).logvol
        t = t.join(e0.rename("logvol_none"), on=CELL); t["dlogvol"] = t.logvol - t.logvol_none
        for m, g_ in t.groupby("method"):
            ms.append(dict(group=grp, method=m, n_cells=len(g_), cov=g_["cov"].mean(), exc_rand=g_.exc_rand.mean(), exc_hold2=g_.exc_hold2.mean(), exc_unseen=g_.exc_unseen.mean(),
                           logvol=g_.logvol.mean(), dlogvol=g_.dlogvol.mean(), vol_ok=g_.vol_ok.mean(), mv_exc_rand=g_.mv_exc_rand.mean()))
    pd.DataFrame(ms).to_csv(f"{OUT}/r10_methods_summary.csv", index=False)
    print(pd.DataFrame(ms).query("group=='informative' and method in @MAIN5")[["method", "cov", "exc_rand", "exc_hold2", "exc_unseen", "dlogvol"]].round(4).to_string())
    print("D vs none volume, informative cells: mean dlogvol", vol[vol.informative].dlogvol_D_vs_none.mean(), "| median", vol.dlogvol_D_vs_none.median(),
          "| matched-volume gap D vs none (informative):", vol[vol.informative].mv_gap_D_vs_none.mean())


def real_tables():
    """H20e/H20f on MovieLens-25M and the post hoc re-report of the H19e settings with D."""
    out, ver = [], []
    sets = [("c10h_i", f"{RAW}/e19r_c10h_i.c*.csv.gz", "post hoc"), ("c10h_ii", f"{RAW}/e19r_c10h_ii.c*.csv.gz", "post hoc"), ("county", f"{RAW}/e19r_county.c*.csv.gz", "post hoc"),
            ("ml25", f"{RAW}/e20r_ml25.c*.csv.gz", "confirmatory")]
    vols = []
    for setting, pat, tag in sets:
        raw = load(pat)
        if raw.empty:
            continue
        raw = raw.drop_duplicates(["split", "method"])
        rule = [m for m in raw.method.unique() if m.startswith("RULE")][0]
        ns = raw.split.nunique()
        for m, g in raw.groupby("method"):
            d = dict(setting=setting, label=tag, method=m, n_splits=ns)
            for c in METRICS:
                if c in g and g[c].notna().any():
                    mm, lo, hi = tci(g[c]); d[c] = mm; d[c + "_lo"] = lo; d[c + "_hi"] = hi
            out.append(d)
        pv = {c: raw.pivot(index="split", columns="method", values=c) for c in ("exc_rand", "exc_hold2", "logvol", "mv_exc_rand", "vol_ok", "cov")}
        ex = pv["exc_rand"]
        row = dict(setting=setting, label=tag, n_splits=ns, **{f"exc_rand_{n}": ex[m].mean() for n, m in (("none", "E-none"), ("mq", "E-mq"), ("GCC", "GCC"), ("rule", rule), ("D", D), ("mq_m", "E-mq|m"), ("GCC_m", "GCC|m"), ("D_m", D + "|m"))})
        row.update(exc_hold2_none=pv["exc_hold2"]["E-none"].mean(), exc_hold2_D=pv["exc_hold2"][D].mean(), cov_D=pv["cov"][D].mean())
        dn = ex["E-none"] - ex[D]; m_, lo_, hi_ = tci(dn)
        row.update(none_minus_D=m_, none_minus_D_t_lo=lo_, none_minus_D_t_hi=hi_)
        dl = pv["logvol"][D] - pv["logvol"]["E-none"]; mv_, vlo, vhi = tci(dl)
        row.update(dlogvol_D_vs_none=mv_, dlogvol_t_lo=vlo, dlogvol_t_hi=vhi, dlogvol_sd=float(dl.std(ddof=1)), vol_ok_D=pv["vol_ok"][D].mean(), vol_ok_none=pv["vol_ok"]["E-none"].mean())
        row.update(mv_gap_D_vs_none=float((pv["mv_exc_rand"][D] - ex["E-none"]).mean()), mv_gap_Dm_vs_none=float((pv["mv_exc_rand"][D + "|m"] - ex["E-none"]).mean()))
        rr = raw[raw.method == rule]
        for n, m in (("none", "E-none"), ("mq", "E-mq"), ("GCC", "GCC"), ("rule", "RULE")):
            dd = ex[D] - ex[rule] if n == "rule" else ex[D] - ex[m]
            mm, lo, hi = tci(dd)
            row.update({f"D_minus_{n}": mm, f"D_minus_{n}_t_lo": lo, f"D_minus_{n}_t_hi": hi})
            col = f"bsdD_vs_{m}"
            if col in rr and rr[col].notna().any():
                bsd = float(rr[col].mean()); row.update({f"D_minus_{n}_boot_lo": mm - 1.96 * bsd, f"D_minus_{n}_boot_hi": mm + 1.96 * bsd, f"D_minus_{n}_boot_sd": bsd})
        means = [ex[m].mean() for m in ("E-none", "E-mq", "GCC", rule, D)]
        row["five_spread"] = max(means) - min(means); row["uninformative"] = bool(row["five_spread"] <= 0.01)
        if "sval_E-rq" in rr and rr["sval_E-rq"].notna().any():
            a = rr.set_index("split")["sval_E-rq"]; b = ex[D].reindex(a.index)
            row.update(val_gap_pearson=float(np.corrcoef(a, b)[0, 1]), val_gap_spearman=float(stats.spearmanr(a, b)[0]))
        vols.append(row)
    pd.DataFrame(out).to_csv(f"{OUT}/r10_real_cells.csv", index=False)
    v = pd.DataFrame(vols); v.to_csv(f"{OUT}/r10_real_summary.csv", index=False)
    with pd.option_context("display.width", 250):
        print(v.round(4).T.to_string())
    if "ml25" in set(v.setting):
        r = v[v.setting == "ml25"].iloc[0]
        mins = min(r.exc_rand_mq, r.exc_rand_GCC, r.exc_rand_rule)
        f1 = bool(r.none_minus_D > 0.01 and r.none_minus_D_t_lo > 0)
        f2 = bool(r.exc_rand_D <= mins + 0.01)
        rob = bool(f1 and f2 and all((r.get(f"D_minus_{n}_t_hi", np.nan) <= 0.01) and (r.get(f"D_minus_{n}_boot_hi", np.nan) <= 0.01) for n in ("mq", "GCC", "rule")))
        print(f"H20f (i) {f1}: none - D = {r.none_minus_D:.4f} (t {r.none_minus_D_t_lo:.4f} to {r.none_minus_D_t_hi:.4f}); (ii) {f2}: D {r.exc_rand_D:.4f} vs min(E-mq, GCC, rule) {mins:.4f} (+0.01); robust (all upper ends <= 0.01) {rob}; uninformative {r.uninformative}")
        pd.DataFrame([dict(h="H20f", i=f1, ii=f2, passed=bool(f1 and f2), robust=rob, none_minus_D=r.none_minus_D, none_minus_D_lo=r.none_minus_D_t_lo, exc_D=r.exc_rand_D, min_comp=mins, uninformative=bool(r.uninformative))]).to_csv(f"{OUT}/r10_h20f.csv", index=False)
    if len(v) == 4:
        md = float(v.dlogvol_D_vs_none.median())
        txt = "D costs volume" if md > 0.1 else ("D is smaller" if md < -0.1 else "no volume difference at this resolution")
        print(f"H20e: median over the four real settings of logvol(D) - logvol(E-none) = {md:.3f}: {txt}; per setting", dict(zip(v.setting, v.dlogvol_D_vs_none.round(3))),
              "exc_rand D / none:", dict(zip(v.setting, zip(v.exc_rand_D.round(4), v.exc_rand_none.round(4)))))


if __name__ == "__main__":
    raw = load_syn()
    if not raw.empty:
        synthetic(raw, np.random.default_rng(20))
    real_tables()
