"""Aggregate Brief rev. 6 runs: E18 (H18 closure on fresh generators + controls), E18b/c (rho-hat on real data and on the E15/E16 cells), closure on E15/E16, CIFAR-10H, county votes.
Usage: aggregate_r8.py   (reads results/raw/e18*, e15_*, e13_scale, e17_scale; writes results/r8_*.csv, e16_cells.csv, e16_paired.csv)
C = 1 - mean exc_unseen(repair) / mean exc_unseen(none) per cell; intervals: paired replicate (split) bootstrap, B = 500, resampling replicates and recomputing the ratio (same index for both methods).
Cells with mean exc_unseen(none) < ELIG are 'ineligible' (no gap to close) and excluded from the a/b/d verdict counts, which also report the literal count."""
import glob, os
import numpy as np, pandas as pd
from scipy import stats
from scipy.stats import spearmanr

RAW, OUT = "results/raw", "results"
rng = np.random.default_rng(18)
ELIG, B = 0.04, 500
H18 = ["hln3", "hdir3", "cdir3", "pe3", "hmix3"]
SEE = ["hln3", "hdir3", "cdir3", "hmix3"]
GB = ["hln2", "hdir2", "cdir2", "pe2", "hmix2"]; GA = ["hln", "hdir", "cdir", "pe", "hmis"]
REPS = ["rs_gb", "rs_poly", "mq_gb", "mq_poly", "orc", "mo", "mpn", "mcls", "mt_gb", "mt_poly", "m10_gb", "m10_poly"]


def wilson(k, n, z=1.96):
    if n == 0:
        return (np.nan, np.nan)
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def tci(x):
    x = np.asarray(x, float); x = x[~np.isnan(x)]
    if len(x) < 2:
        return (np.nan, np.nan, np.nan)
    m, se = x.mean(), x.std(ddof=1) / np.sqrt(len(x)); h = stats.t.ppf(0.975, len(x) - 1) * se
    return m, m - h, m + h


def closure(a, b):
    """a, b: paired per-replicate exc_unseen of repair and none."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    ok = ~np.isnan(a) & ~np.isnan(b); a, b = a[ok], b[ok]
    idx = rng.integers(0, len(a), (B, len(a)))
    bs = 1 - a[idx].mean(1) / b[idx].mean(1)
    return 1 - a.mean() / b.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)


def load(pattern):
    fs = sorted(glob.glob(pattern))
    return pd.concat([pd.read_csv(f) for f in fs], ignore_index=True) if fs else pd.DataFrame()


def cell_table(raw, keys, mets):
    rows = []
    for key, g in raw.groupby(keys + ["method"]):
        d = dict(zip(keys + ["method"], key)); d["R"] = g.rep.nunique() if "rep" in g else g.split.nunique()
        for c in mets:
            if c in g and g[c].notna().any():
                m, lo, hi = tci(g[c]); d[c] = m; d[c + "_lo"] = lo; d[c + "_hi"] = hi
        rows.append(d)
    return pd.DataFrame(rows)


def closure_table(raw, src, rho=None):
    """one row per (family, K, tv, repair): C with CI, exc_none, eligibility, dlogvol (repair - none) and the vol flag; rho-hat (cell mean, 2.5/97.5 percentiles over replicates)."""
    out = []
    for (fam, K, tv), g in raw.groupby(["family", "K", "tv"]):
        P = g.pivot(index="rep", columns="method", values="exc_unseen"); V = g.pivot(index="rep", columns="method", values="logvol")
        Vo = g.pivot(index="rep", columns="method", values="vol_ok")
        Px = g.pivot(index="rep", columns="method", values="exc_x")
        n0 = P["euc.none"]
        for r in REPS:
            m = f"euc.{r}"
            if m not in P:
                continue
            c, lo, hi = closure(P[m].values, n0.values)
            dv = np.nanmean((V[m] - V["euc.none"]).values)
            row = dict(src=src, family=fam, K=K, tv=tv, repair=r, C=c, C_lo=lo, C_hi=hi, exc_none=n0.mean(), exc_repair=P[m].mean(), eligible=bool(n0.mean() >= ELIG),
                       dlogvol=dv, vol_flag=bool(abs(dv) > 0.3), vol_ok_min=float(min(Vo[m].mean(), Vo["euc.none"].mean())),
                       exc_x_none=Px["euc.none"].mean(), exc_x_repair=Px[m].mean(), R=len(P))
            if rho is not None:
                rg = rho[(rho.family == fam) & (rho.K == K) & (rho.tv == tv)]
                for k in ("gb", "poly"):
                    v = rg[f"rhohat_{k}"].values
                    row[f"rhohat_{k}"] = v.mean(); row[f"rhohat_{k}_lo"] = np.percentile(v, 2.5); row[f"rhohat_{k}_hi"] = np.percentile(v, 97.5)
                    row[f"rhohat_{k}_swap"] = rg[f"rhohat_{k}_swap"].mean()
            else:
                for k in ("gb", "poly"):
                    v = g.drop_duplicates("rep")[f"rhohat_{k}"].values
                    row[f"rhohat_{k}"] = v.mean(); row[f"rhohat_{k}_lo"] = np.percentile(v, 2.5); row[f"rhohat_{k}_hi"] = np.percentile(v, 97.5)
                    row[f"rhohat_{k}_swap"] = g.drop_duplicates("rep")[f"rhohat_{k}_swap"].mean()
            out.append(row)
    return pd.DataFrame(out)


MET = ["cov", "ws", "exc_unseen", "exc_cls", "exc_min", "exc_ent", "exc_x", "exc_xg", "gap_unseen", "logvol", "vol_ok", "rhohat_gb", "rhohat_poly"]
tables = {}
# ============================================================ H18 main cells and controls
raw = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/e18_*3.csv.gz"))], ignore_index=True) if glob.glob(f"{RAW}/e18_*3.csv.gz") else pd.DataFrame()
if len(raw):
    fams = sorted(raw.family.unique()); print("H18 families", fams, "reps", raw.groupby(["family", "K", "tv"]).rep.nunique().min())
    cells = cell_table(raw, ["family", "K", "tv"], MET); cells.to_csv(f"{OUT}/r8_h18_cells.csv", index=False)
    cl = closure_table(raw, "H18"); tables["H18"] = cl
    # ---- verdicts
    V = []
    cg = cl[cl.repair == "rs_gb"]; co = cl[cl.repair == "orc"]
    a = cg[cg.family.isin(SEE)]; o = co[co.family.isin(SEE)]
    ea, eo = a[a.eligible], o[o.eligible]
    k1, n1 = int((ea.C >= 0.5).sum()), len(ea); k2, n2 = int((eo.C >= 0.75).sum()), len(eo)
    V.append(dict(hyp="H18a", part="rs_gb C>=0.5 (eligible cells of hln3,hdir3,cdir3,hmix3)", k=k1, n=n1, n_cells=len(a), n_excluded=len(a) - n1, threshold=">=80%",
                  frac=k1 / max(n1, 1), wilson_lo=wilson(k1, n1)[0], wilson_hi=wilson(k1, n1)[1], passes=bool(n1 and k1 / n1 >= 0.8)))
    V.append(dict(hyp="H18a", part="oracle C>=0.75 (eligible cells)", k=k2, n=n2, n_cells=len(o), n_excluded=len(o) - n2, threshold=">=80%",
                  frac=k2 / max(n2, 1), wilson_lo=wilson(k2, n2)[0], wilson_hi=wilson(k2, n2)[1], passes=bool(n2 and k2 / n2 >= 0.8)))
    for r in ("rs_poly", "mq_gb", "mq_poly"):         # descriptive companions
        x = cl[(cl.repair == r) & cl.family.isin(SEE) & cl.eligible]
        thr = 0.5
        V.append(dict(hyp="H18a_descriptive", part=f"{r} C>=0.5 (eligible cells)", k=int((x.C >= thr).sum()), n=len(x), n_cells=24, n_excluded=24 - len(x), threshold="descriptive",
                      frac=(x.C >= thr).mean() if len(x) else np.nan))
    # H18b: |exc(mq_gb) - exc(rs_gb)| < 0.01 in >= 60% of 24 cells (difference of exc values, per cell mean)
    d = []
    for (fam, K, tv), g in raw[raw.family.isin(SEE)].groupby(["family", "K", "tv"]):
        P = g.pivot(index="rep", columns="method", values="exc_unseen")
        diff = (P["euc.mq_gb"] - P["euc.rs_gb"]).values; m = diff.mean()
        idx = rng.integers(0, len(diff), (B, len(diff))); bs = diff[idx].mean(1)
        d.append(dict(family=fam, K=K, tv=tv, diff=m, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), within=bool(abs(m) < 0.01), ci_within=bool(np.percentile(bs, 2.5) > -0.01 and np.percentile(bs, 97.5) < 0.01)))
    d = pd.DataFrame(d); d.to_csv(f"{OUT}/r8_h18b_cells.csv", index=False)
    kb = int(d.within.sum())
    V.append(dict(hyp="H18b", part="|exc(mq_gb)-exc(rs_gb)|<0.01 (24 cells)", k=kb, n=len(d), n_cells=len(d), n_excluded=0, threshold=">=60%", frac=kb / len(d),
                  wilson_lo=wilson(kb, len(d))[0], wilson_hi=wilson(kb, len(d))[1], passes=bool(kb / len(d) >= 0.6)))
    V.append(dict(hyp="H18b_descriptive", part="same, cells where the whole bootstrap interval lies inside +-0.01", k=int(d.ci_within.sum()), n=len(d), threshold="descriptive", frac=d.ci_within.mean()))
    V.append(dict(hyp="H18b_descriptive", part="mean signed diff exc(mq_gb)-exc(rs_gb); cells mq worse by >=0.01 / better by >=0.01", k=int((d["diff"] >= 0.01).sum()), n=int((d["diff"] <= -0.01).sum()), threshold="descriptive", frac=d["diff"].mean()))
    # H18d: pe3
    p3 = cg[cg.family == "pe3"]; ep = p3[p3.eligible]
    kd = int((ep.C < 0.5).sum())
    V.append(dict(hyp="H18d", part="pe3 C(rs_gb)<0.5, eligible cells (of 6 cells)", k=kd, n=len(ep), n_cells=len(p3), n_excluded=len(p3) - len(ep), threshold=">=4 of 6",
                  frac=kd / max(len(ep), 1), wilson_lo=wilson(kd, len(ep))[0], wilson_hi=wilson(kd, len(ep))[1], passes=bool(kd >= 4)))
    V.append(dict(hyp="H18d", part="pe3 C(rs_gb)<0.5, all 6 cells whatever their eligibility", k=int((p3.C < 0.5).sum()), n=len(p3), n_cells=len(p3), n_excluded=0, threshold=">=4 of 6", passes=bool((p3.C < 0.5).sum() >= 4)))
    # H18c: Spearman across the 30 cells
    def sp(df, cc="C", rr="rhohat_gb"):
        if len(df) < 4:
            return np.nan, np.nan, np.nan
        s = spearmanr(df[rr], df[cc])[0]
        bs = [spearmanr(df[rr].values[i], df[cc].values[i])[0] for i in (rng.integers(0, len(df), len(df)) for _ in range(1000))]
        return s, np.nanpercentile(bs, 2.5), np.nanpercentile(bs, 97.5)
    s, lo, hi = sp(cg)
    V.append(dict(hyp="H18c", part="Spearman(rho-hat_gb cell mean, C(rs_gb)) across all 30 cells (cell-bootstrap CI)", k=np.nan, n=len(cg), n_cells=len(cg), threshold=">=0.5", frac=s, wilson_lo=lo, wilson_hi=hi, passes=bool(s >= 0.5)))
    for nm, df, rr, cc in (("eligible cells only", cg[cg.eligible], "rhohat_gb", "C"), ("rho-hat_poly vs C(rs_poly)", cl[cl.repair == "rs_poly"], "rhohat_poly", "C"),
                           ("rho-hat_gb swap direction", cg, "rhohat_gb_swap", "C"), ("rho-hat_gb vs C(mq_gb)", cl[cl.repair == "mq_gb"], "rhohat_gb", "C"),
                           ("rho-hat_gb vs C(orc)", co, "rhohat_gb", "C")):
        s, lo, hi = sp(df, cc, rr)
        V.append(dict(hyp="H18c_descriptive", part=f"Spearman, {nm}", n=len(df), n_cells=len(df), threshold="descriptive", frac=s, wilson_lo=lo, wilson_hi=hi))
    pv = pd.DataFrame(V); pv.to_csv(f"{OUT}/r8_h18_verdicts.csv", index=False); print(pv.round(3).to_string())
    # ---- controls (descriptive): family-level means over the 6 cells of exc_unseen, x-slice excess, log-volume change vs no scale, C, counts of vol-flagged cells
    cc = cl.groupby(["family", "repair"]).agg(C_mean=("C", "mean"), exc_unseen=("exc_repair", "mean"), exc_x=("exc_x_repair", "mean"), dlogvol_mean=("dlogvol", "mean"),
                                              n_vol_flag=("vol_flag", "sum"), n_cells=("C", "size")).reset_index()
    cc0 = cl[cl.repair == "rs_gb"].groupby("family").agg(exc_unseen_none=("exc_none", "mean"), exc_x_none=("exc_x_none", "mean")).reset_index()
    cc.merge(cc0, on="family").to_csv(f"{OUT}/r8_h18_controls.csv", index=False)
    # ---- controls (descriptive): bins, n_cal, mpn / mcls
    ncs = []
    for nc, f in ((200, "e18_hln3_ncal200"), (500, "e18_hln3_ncal500")):
        if os.path.exists(f"{RAW}/{f}.csv.gz"):
            x = pd.read_csv(f"{RAW}/{f}.csv.gz"); x["ncal"] = nc; ncs.append(x)
    main_h = raw[raw.family == "hln3"].copy(); main_h["ncal"] = 1000; ncs.append(main_h)
    nraw = pd.concat(ncs, ignore_index=True)
    ncell = cell_table(nraw, ["ncal", "family", "K", "tv"], MET); ncell.to_csv(f"{OUT}/r8_h18_ncal_cells.csv", index=False)
    nclo = pd.concat([closure_table(g, f"ncal{nc}").assign(ncal=nc) for nc, g in nraw.groupby("ncal")], ignore_index=True); nclo.to_csv(f"{OUT}/r8_h18_ncal_closure.csv", index=False)
    print(nclo[nclo.repair.isin(["rs_gb", "mq_gb", "mt_gb", "m10_gb", "mpn", "mcls"])].groupby(["ncal", "repair"])[["C", "dlogvol", "exc_repair", "exc_x_repair"]].mean().round(3).to_string())
else:
    print("no H18 raw")

# ============================================================ E15/E16 closure (post hoc), with rho-hat regenerated from the seeds
e15 = load(f"{RAW}/e15_*.csv.gz")
if len(e15):
    e15 = e15[~e15.method.str.startswith("nullperm")]
    rho = load(f"{RAW}/e18c_rho_*.csv")
    for grp, fl, lab in (("B", GB, "E16B"), ("A", GA, "E16A")):
        sub = e15[e15.family.isin(fl)]
        r_ = rho[rho.family.isin(fl)] if len(rho) else None
        have_rho = r_ is not None and len(r_) and all(f in set(r_.family) for f in sub.family.unique())
        tables[lab] = closure_table(sub, lab, r_ if have_rho else None) if have_rho else None
        if not have_rho:
            print("no rho-hat for", lab)
    # e16_cells / e16_paired in the schema figtab-repo asked for (the old Fig 4 generator)
    cells16 = pd.read_csv(f"{OUT}/r7_h16_cells.csv"); cells16.to_csv(f"{OUT}/e16_cells.csv", index=False)
    con = pd.read_csv(f"{OUT}/r7_h16_contrasts.csv")
    pr = con[con.contrast == "H16a"].copy()
    pr["model"] = pr.a.str.replace("euc.mq_", "", regex=False)
    pr["diff"] = -pr.adv; pr["diff_lo"] = -pr.adv_hi; pr["diff_hi"] = -pr.adv_lo; pr["dlogvol"] = pr.dlogvol_a_minus_b
    pr[["group", "family", "K", "tv", "model", "diff", "diff_lo", "diff_hi", "dlogvol", "vol_flag"]].to_csv(f"{OUT}/e16_paired.csv", index=False)

allc = [t for t in tables.values() if t is not None]
if allc:
    CL = pd.concat(allc, ignore_index=True); CL.to_csv(f"{OUT}/r8_closure.csv", index=False)
    lad = CL[CL.repair.isin(["rs_poly", "rs_gb", "mq_gb", "orc"])].groupby(["src", "repair"]).agg(C_median=("C", "median"), C_min=("C", "min"), C_max=("C", "max"), n=("C", "size"),
                                                                                              n_elig=("eligible", "sum")).reset_index()
    lad.to_csv(f"{OUT}/r8_ladder.csv", index=False); print(lad.round(3).to_string())
    # post hoc rho-hat vs C over the E16 cells and over all cells
    ph = []
    for nm, srcs in (("E16B", ["E16B"]), ("E16A", ["E16A"]), ("E16 A+B", ["E16A", "E16B"]), ("H18+E16", ["H18", "E16A", "E16B"])):
        df = CL[CL.src.isin(srcs) & (CL.repair == "rs_gb")]
        if len(df) >= 4:
            ph.append(dict(cells=nm, n=len(df), spearman_rhohat_gb_C_rs_gb=spearmanr(df.rhohat_gb, df.C)[0], n_eligible=int(df.eligible.sum()),
                           spearman_eligible=spearmanr(df[df.eligible].rhohat_gb, df[df.eligible].C)[0] if df.eligible.sum() >= 4 else np.nan))
    pd.DataFrame(ph).to_csv(f"{OUT}/r8_rho_vs_C_posthoc.csv", index=False); print(pd.DataFrame(ph).round(3).to_string())

# ============================================================ real data: CIFAR-10H (E13) and county (E17), C without an oracle, rho-hat from E18b
real = []
sc = load(f"{RAW}/e13_scale.csv.gz")
if len(sc):
    sc["exc_unseen"] = sc[["exc_cls", "exc_min", "exc_ent"]].max(1)
    rr = pd.read_csv(f"{RAW}/e18_rho_c10h.csv") if os.path.exists(f"{RAW}/e18_rho_c10h.csv") else None
    for (pn, tg), g in sc[sc.target.isin(["full", "N10"])].groupby(["predictor", "target"]):
        P = g.pivot(index="split", columns="method", values="exc_unseen")
        for m, lab in (("euc.mp", "Mondrian ||p-hat|| terciles"), ("euc.emb", "rescale sigma-hat (emb, log ridge)"), ("euc.embr", "rescale sigma-hat (embr, RMS ridge)"), ("euc.mxa", "Mondrian sigma-hat (emb terciles)"), ("euc.loc", "rescale loc")):
            c, lo, hi = closure(P[m].values, P["euc.none"].values)
            row = dict(data="CIFAR-10H", predictor=pn, target=tg, repair=m, label=lab, C=c, C_lo=lo, C_hi=hi, exc_none=P["euc.none"].mean(), exc_repair=P[m].mean(), n_splits=len(P))
            if rr is not None:
                x = rr[(rr.predictor == pn) & (rr.target == tg)]
                for k in ("emb", "embr", "loc"):
                    row[f"rhohat_{k}"] = x[f"rhohat_{k}"].mean(); row[f"rhohat_{k}_lo"], row[f"rhohat_{k}_hi"] = np.percentile(x[f"rhohat_{k}"], [2.5, 97.5])
            real.append(row)
ct = load(f"{RAW}/e17_scale.csv.gz")
if len(ct):
    P = ct.pivot(index="split", columns="method", values="exc_unseen")
    rr = pd.read_csv(f"{RAW}/e18_rho_county.csv") if os.path.exists(f"{RAW}/e18_rho_county.csv") else None
    for m in ("euc.mq_gb", "euc.rs_gb", "euc.mq5_gb", "euc.mq_poly", "euc.rs_poly", "euc.mpn", "euc.mvs"):
        c, lo, hi = closure(P[m].values, P["euc.none"].values)
        row = dict(data="county votes", predictor="fit", target="2020", repair=m, label=m, C=c, C_lo=lo, C_hi=hi, exc_none=P["euc.none"].mean(), exc_repair=P[m].mean(), n_splits=len(P))
        if rr is not None:
            for k in ("gb", "poly"):
                row[f"rhohat_{k}"] = rr[f"rhohat_{k}"].mean(); row[f"rhohat_{k}_lo"], row[f"rhohat_{k}_hi"] = np.percentile(rr[f"rhohat_{k}"], [2.5, 97.5])
        real.append(row)
if real:
    pd.DataFrame(real).to_csv(f"{OUT}/r8_real.csv", index=False); print(pd.DataFrame(real).round(3).drop(columns=["label"]).to_string())
