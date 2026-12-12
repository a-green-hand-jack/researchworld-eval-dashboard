"""Hypothesis tests H1-H6, E1-E3 as specified in DESIGN.md.  Reads results/runs + results/derived/{cells.csv,inst.pkl}.
Writes results/derived/*.csv and results/derived/hyp.json.   Usage: python code/an_hyp.py"""
import os, sys, json, pickle
import numpy as np, pandas as pd
from scipy.stats import spearmanr, rankdata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis_lib import *

OUT = os.path.join(RES, "derived")
cells = pd.read_csv(os.path.join(OUT, "cells.csv"))
inst = pickle.load(open(os.path.join(OUT, "inst.pkl"), "rb"))
HYP = {}
NB = 1000
DS_SMALL = ["german", "pima", "gmsc", "acs_income", "acs_pubcov"]  # no arrhythmia
REFS = {}


def ref(ds, kind):
    if (ds, kind) not in REFS:
        REFS[(ds, kind)] = load_ref(ds, kind)
    return REFS[(ds, kind)]


def is_exact_ref(ds, kind):
    r = ref(ds, kind)
    return r is not None and r["kind"] in ("exact-enum", "exact-tree")


def K(exp, ds, kind, c=0, ms=0, mode="fixed", B=100):
    return (exp, ds, kind, ms, c, mode, B)


def cell(exp, ds, kind, c=0, ms=0, mode="fixed", B=100):
    q = cells[(cells.exp == exp) & (cells.ds == ds) & (cells.model == kind) & (cells.c == c) & (cells.ms == ms)
              & (cells["mode"] == mode) & (cells.B == B)]
    return q.iloc[0] if len(q) else None


# ---------------------------------------------------------------- H1
def h1():
    q = cells[cells.exp == "kauto"].copy()
    rows = []
    for _, r in q.iterrows():
        ro = dict(ds=r.ds, model=r.model, d=r.d, O3=r.O3, lo=r.O3_lo, hi=r.O3_hi, verdict=r.verdict,
                  v80=r.verdict80, v95=r.verdict95, frac_unrel=r.frac_unrel, O1=r.O1, chance=r.chance3,
                  accO3=r.get("accO3", np.nan), relerr=r.get("relerr", np.nan), exhaustive=r.exhaustive,
                  rows=r.rows_mean)
        n0 = cell("kauto_nol1", r.ds, r.model)
        ro["O3_nol1"] = n0.O3 if n0 is not None else np.nan
        rows.append(ro)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "h1_default.csv"), index=False)
    res = {}
    small = t[t.d <= 10]
    res["small_all_deterministic"] = bool((small.verdict == "deterministic").all()) if len(small) else None
    big = t[t.d > 10]
    res["per_big_dataset_has_nonadequate"] = {ds: bool((g.verdict != "adequate").any()) for ds, g in big.groupby("ds")}
    res["n_cells"] = int(len(t)); res["verdict_counts"] = t.verdict.value_counts().to_dict()
    res["n_big_adequate"] = int((big.verdict == "adequate").sum()); res["n_big"] = int(len(big))
    HYP["H1"] = res
    return t


# ---------------------------------------------------------------- H2
def h2():
    """Pre-specified: OLS slope of log D on log c over ALL non-exhaustive c.  Post hoc variant ('ex1'): c>=2 only (Kernel at c=1,
    i.e. M=2d+1 samples, is numerically singular in most cells: |phi|>1 for probability games, see frac_blowup)."""
    rows = []
    for ds in DATASETS:
        for kind in MODELS:
            for exp in ["kern", "perm", "lev"]:
                cs, D2 = [], []
                for c in [1, 2, 4, 8, 16, 32, 64]:
                    cl = cell(exp, ds, kind, c)
                    k = K(exp, ds, kind, c)
                    if cl is None or cl.exhaustive or k not in inst:
                        continue
                    cs.append(c); D2.append(inst[k]["D2"])
                if len(cs) < 3:
                    continue
                cs = np.array(cs); D2 = np.array(D2)  # (nc, N)
                idx = boot_idx(D2.shape[1], NB, seed=2)
                rec = dict(ds=ds, model=kind, exp=exp, n_c=len(cs), c_min=int(cs.min()), c_max=int(cs.max()))
                for tag, keep in [("", np.ones(len(cs), bool)), ("_ex1", cs >= 2)]:
                    if keep.sum() < 3:
                        continue
                    lc = np.log(cs[keep])
                    def slope(Dm):
                        return np.polyfit(lc, 0.5 * np.log(Dm), 1)[0]
                    s0 = slope(D2[keep].mean(1))
                    sb = np.array([slope(D2[keep][:, ii].mean(1)) for ii in idx])
                    lo, hi = np.quantile(sb, [0.025, 0.975])
                    rec.update({f"slope{tag}": s0, f"lo{tag}": lo, f"hi{tag}": hi, f"contains_m05{tag}": bool(lo <= -0.5 <= hi),
                                f"n_c{tag}": int(keep.sum())})
                rows.append(rec)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "h2_slopes.csv"), index=False)
    if len(t):
        res = {}
        for e, g in t.groupby("exp"):
            res[e] = dict(n=int(len(g)), n_contains=int(g.contains_m05.sum()), median_slope=float(g.slope.median()),
                          min_slope=float(g.slope.min()), max_slope=float(g.slope.max()))
            if "slope_ex1" in g:
                gg = g.dropna(subset=["slope_ex1"])
                res[e].update(n_ex1=int(len(gg)), n_contains_ex1=int(gg.contains_m05_ex1.sum()),
                              median_slope_ex1=float(gg.slope_ex1.median()), min_slope_ex1=float(gg.slope_ex1.min()),
                              max_slope_ex1=float(gg.slope_ex1.max()),
                              n_within_band_ex1=int(((gg.slope_ex1 >= -0.6) & (gg.slope_ex1 <= -0.4)).sum()))
        HYP["H2"] = res
    return t


# ---------------------------------------------------------------- H3
def h3():
    rows = []
    for kind in MODELS:
        for exp in ["kern", "perm"]:
            ds_ok = [ds for ds in DATASETS if K(exp, ds, kind, 8) in inst]
            if len(ds_ok) < 6:
                continue
            ld = np.log([D_OF[ds] for ds in ds_ok])
            vals = [inst[K(exp, ds, kind, 8)]["O3"] for ds in ds_ok]
            rho0 = spearmanr(ld, [v.mean() for v in vals])[0]
            rng = np.random.RandomState(3)
            rb = []
            for b in range(NB):
                m = [v[rng.randint(0, len(v), len(v))].mean() for v in vals]
                rb.append(spearmanr(ld, m)[0])
            rb = np.array(rb)
            rows.append(dict(model=kind, exp=exp, rho=rho0, lo=np.nanquantile(rb, .025), hi=np.nanquantile(rb, .975),
                             holds=bool(rho0 <= -0.6), **{ds: v.mean() for ds, v in zip(ds_ok, vals)}))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "h3_dimension.csv"), index=False)
    if len(t):
        HYP["H3"] = dict(n_groups=int(len(t)), n_holds=int(t.holds.sum()))
    return t


# ---------------------------------------------------------------- H4
def h4():
    rows, pts = [], []
    for ds in DATASETS:
        for kind in MODELS:
            if not is_exact_ref(ds, kind):
                continue
            rf = ref(ds, kind)["ref"]
            for exp in ["kern", "perm"]:
                for c in [2, 4, 8, 16]:
                    cl = cell(exp, ds, kind, c)
                    if cl is None or cl.exhaustive:
                        continue
                    r = load_runs(exp, ds, kind, 0, c)
                    phi = r["phi"]; N = len(phi)
                    o3 = inst[K(exp, ds, kind, c)]["O3"]
                    order = np.argsort(-np.abs(rf), axis=1, kind="stable")
                    a, b = order[:, 2], order[:, 3]
                    ia = np.arange(N)
                    gap = np.abs(rf)[ia, a] - np.abs(rf)[ia, b]
                    diffs = np.abs(phi)[ia, :, a] - np.abs(phi)[ia, :, b]  # (N,R)
                    sd = diffs.std(axis=1, ddof=1)
                    ok = sd > 0
                    g = gap[ok] / sd[ok]
                    rho = spearmanr(g, o3[ok])[0] if ok.sum() > 5 else np.nan
                    imperf = o3[ok] < 1 - 1e-9
                    rows.append(dict(ds=ds, model=kind, exp=exp, c=c, rho=rho, n=int(ok.sum()),
                                     frac_g_lt1=float((g < 1).mean()), frac_imperfect=float(imperf.mean()),
                                     frac_imperfect_g_lt2=float((g[imperf] < 2).mean()) if imperf.any() else np.nan,
                                     O3_g_lt1=float(o3[ok][g < 1].mean()) if (g < 1).any() else np.nan,
                                     O3_g_ge3=float(o3[ok][g >= 3].mean()) if (g >= 3).any() else np.nan))
                    for gi, oi in zip(g, o3[ok]):
                        pts.append((ds, kind, exp, c, gi, oi))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "h4_gap.csv"), index=False)
    pd.DataFrame(pts, columns=["ds", "model", "exp", "c", "g", "O3"]).to_csv(os.path.join(OUT, "h4_points.csv"), index=False)
    if len(t):
        HYP["H4"] = dict(n_cells=int(len(t)), median_rho=float(t.rho.median()),
                         q25_rho=float(t.rho.quantile(.25)), q75_rho=float(t.rho.quantile(.75)),
                         median_frac_imperfect_g_lt2=float(t.frac_imperfect_g_lt2.median()))
    return t


# ---------------------------------------------------------------- H5
def mean_expl(phi, n=6):
    return phi[:, :n].mean(1, keepdims=True)


def h5():
    rows = []
    for ds in DATASETS:
        if ds == "arrhythmia":
            continue
        for kind in MODELS:
            kA = K("kern", ds, kind, 16)
            if kA not in inst:
                continue
            cA = cell("kern", ds, kind, 16)
            A = 1 - inst[kA]["O3"]
            row = dict(ds=ds, model=kind, A=A.mean(), A_det=bool(cA.exhaustive), N=len(A))
            kB = K("bg", ds, kind, 16, 0, "redraw", 100)
            if kB in inst:
                Bg = 1 - inst[kB]["O3"]
                dd = Bg - A
                m, lo, hi = boot_ci(dd, seed=5)
                row.update(Bg=Bg.mean(), BgA=m, BgA_lo=lo, BgA_hi=hi)
            # refit
            if kind != "lr" and all(K("refit", ds, kind, 16, ms) in inst or True for ms in [1, 2, 3]):
                runs = [load_runs("kern", ds, kind, 0, 16)] + [load_runs("refit", ds, kind, ms, 16) for ms in [1, 2, 3]]
                if all(r is not None for r in runs):
                    phis = [r["phi"][:, :6] for r in runs]
                    N = phis[0].shape[0]
                    assert all(p.shape[0] == N for p in phis) and all((r["inst"] == runs[0]["inst"]).all() for r in runs)
                    F1, Fm = [], []
                    for a in range(4):
                        for b in range(a + 1, 4):
                            ov = pair_overlap_matrix(phis[a], phis[b], 3)  # (N,6,6)
                            F1.append(np.einsum("nrr->nr", ov).mean(1))  # same run index r in both models (independent seeds)
                            ovm = pair_overlap_matrix(mean_expl(phis[a]), mean_expl(phis[b]), 3)
                            Fm.append(ovm[:, 0, 0])
                    F1 = 1 - np.mean(F1, 0); Fm = 1 - np.mean(Fm, 0)
                    m1, l1, h1_ = boot_ci(F1 - A, seed=6)
                    m2, l2, h2_ = boot_ci(Fm - A, seed=7)
                    row.update(F1=F1.mean(), F1A=m1, F1A_lo=l1, F1A_hi=h1_, Fm=Fm.mean(), FmA=m2, FmA_lo=l2, FmA_hi=h2_)
            rows.append(row)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "h5_sources.csv"), index=False)
    res = {}
    nd = t[~t.A_det]
    if "BgA_lo" in t:
        s = nd.dropna(subset=["BgA_lo"])
        res["bg"] = dict(n=int(len(s)), n_pos=int((s.BgA_lo > 0).sum()), n_neg=int((s.BgA_hi < 0).sum()))
    if "F1A_lo" in t:
        s = nd.dropna(subset=["F1A_lo"])
        res["refit_single"] = dict(n=int(len(s)), n_pos=int((s.F1A_lo > 0).sum()), n_neg=int((s.F1A_hi < 0).sum()))
        res["refit_mean"] = dict(n=int(len(s)), n_pos=int((s.FmA_lo > 0).sum()), n_neg=int((s.FmA_hi < 0).sum()))
    HYP["H5"] = res
    return t


# ---------------------------------------------------------------- H6
def auc(score, bad):
    pos, neg = score[bad], score[~bad]
    if len(pos) == 0 or len(neg) == 0:
        return np.nan
    r = rankdata(np.concatenate([pos, neg]))
    return (r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def h6():
    pts = {}  # (exp, ds) -> list of arrays [cell][inst*pair] (score, bad, inst-id)
    percell = []
    for exp in ["kern", "perm"]:
        for ds in DATASETS:
            for kind in MODELS:
                if not is_exact_ref(ds, kind):
                    continue
                rf = ref(ds, kind)["ref"]
                for ctot in [4, 8, 16]:
                    ch = ctot // 2
                    cl = cell(exp, ds, kind, ch)
                    if cl is None or cl.exhaustive or ctot > 64:
                        continue
                    r = load_runs(exp, ds, kind, 0, ch)
                    phi = r["phi"]; N, R, d = phi.shape
                    sc, bd, ii = [], [], []
                    for p in range(R // 2):
                        a, b = phi[:, 2 * p], phi[:, 2 * p + 1]
                        sa = 1 - np.einsum("nd,nd->n", topk_mask(a, 3).astype(float), topk_mask(b, 3).astype(float)) / 3
                        avg = (a + b) / 2
                        acc = np.einsum("nd,nd->n", topk_mask(avg, 3).astype(float), topk_mask(rf, 3).astype(float)) / 3
                        sc.append(sa); bd.append(acc < 1 - 1e-9); ii.append(np.arange(N))
                    sc, bd, ii = np.concatenate(sc), np.concatenate(bd), np.concatenate(ii)
                    pts.setdefault((exp, ds), []).append(dict(sc=sc, bd=bd, ii=ii, N=N, kind=kind, c=ctot))
                    percell.append(dict(exp=exp, ds=ds, model=kind, c=ctot, auc=auc(sc, bd), base_bad=bd.mean(), n=len(sc),
                                        frac_bad_s0=float(bd[sc == 0].mean()) if (sc == 0).any() else np.nan,
                                        frac_bad_s_pos=float(bd[sc > 0].mean()) if (sc > 0).any() else np.nan))
    pc = pd.DataFrame(percell)
    pc.to_csv(os.path.join(OUT, "h6_percell.csv"), index=False)
    res = {}
    rng = np.random.RandomState(8)
    for exp in ["kern", "perm"]:
        keys = [k for k in pts if k[0] == exp]
        if not keys:
            continue
        def pooled(boot):
            S, Bd = [], []
            for k in keys:
                N = pts[k][0]["N"]
                sel = rng.randint(0, N, N) if boot else np.arange(N)
                cnt = np.bincount(sel, minlength=N)
                for cc in pts[k]:
                    w = cnt[cc["ii"]]
                    S.append(np.repeat(cc["sc"], w)); Bd.append(np.repeat(cc["bd"], w))
            return auc(np.concatenate(S), np.concatenate(Bd))
        a0 = pooled(False)
        ab = np.array([pooled(True) for _ in range(NB)])
        allsc = np.concatenate([c["sc"] for k in keys for c in pts[k]]); allbd = np.concatenate([c["bd"] for k in keys for c in pts[k]])
        res[exp] = dict(auc=float(a0), lo=float(np.nanquantile(ab, .025)), hi=float(np.nanquantile(ab, .975)),
                        n_points=int(len(allsc)), base_bad=float(allbd.mean()),
                        frac_bad_s0=float(allbd[allsc == 0].mean()), frac_bad_s_pos=float(allbd[allsc > 0].mean()),
                        frac_s0=float((allsc == 0).mean()), median_cell_auc=float(pc[pc.exp == exp].auc.median()),
                        supported=bool(np.nanquantile(ab, .025) > 0.70))
    HYP["H6"] = res
    return pc


# ---------------------------------------------------------------- E1 explainer comparison at equal rows
def e1():
    rows = []
    for ds in DATASETS:
        for kind in MODELS:
            cur = {}
            for exp in ["kern", "perm"]:
                xs, ys = [], []
                for c in [1, 2, 4, 8, 16, 32, 64]:
                    cl = cell(exp, ds, kind, c)
                    k = K(exp, ds, kind, c)
                    if cl is None or cl.exhaustive or k not in inst:
                        continue
                    xs.append(np.log10(cl.rows_mean)); ys.append(inst[k]["O3"])
                if len(xs) >= 2:
                    cur[exp] = (np.array(xs), np.array(ys))
            if len(cur) < 2:
                continue
            lo = max(cur["kern"][0].min(), cur["perm"][0].min()); hi = min(cur["kern"][0].max(), cur["perm"][0].max())
            if hi <= lo:
                continue
            grid = np.linspace(lo, hi, 8)
            N = cur["kern"][1].shape[1]
            idx = boot_idx(N, 500, seed=9)
            def curve(exp, ii):
                x, y = cur[exp]
                return np.interp(grid, x, y[:, ii].mean(1))
            diff0 = (curve("kern", np.arange(N)) - curve("perm", np.arange(N))).mean()
            db = np.array([(curve("kern", ii) - curve("perm", ii)).mean() for ii in idx])
            rows.append(dict(ds=ds, model=kind, diff=diff0, lo=np.quantile(db, .025), hi=np.quantile(db, .975),
                             rows_lo=10 ** lo, rows_hi=10 ** hi))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "e1_kern_vs_perm.csv"), index=False)
    if len(t):
        HYP["E1"] = dict(n=int(len(t)), kern_better=int((t.lo > 0).sum()), perm_better=int((t.hi < 0).sum()))
    return t


# ---------------------------------------------------------------- E2 default L1
def e2():
    rows = []
    for ds in ["german", "acs_pubcov", "arrhythmia"]:
        for kind in ["lr", "xgb", "mlp"]:
            a, b = K("kauto", ds, kind), K("kauto_nol1", ds, kind)
            if a not in inst or b not in inst:
                continue
            ra, rb = load_runs("kauto", ds, kind), load_runs("kauto_nol1", ds, kind)
            nz = (np.abs(ra["phi"]) > 1e-12).sum(-1).mean()
            d_o3 = inst[a]["O3"] - inst[b]["O3"]
            row = dict(ds=ds, model=kind, O3_default=inst[a]["O3"].mean(), O3_nol1=inst[b]["O3"].mean(),
                       diff=boot_ci(d_o3, seed=10)[0], lo=boot_ci(d_o3, seed=10)[1], hi=boot_ci(d_o3, seed=10)[2],
                       n_nonzero_default=float(nz), n_nonzero_nol1=float((np.abs(rb["phi"]) > 1e-12).sum(-1).mean()))
            if "accO3" in inst[a] and "accO3" in inst[b]:
                dd = inst[a]["accO3"] - inst[b]["accO3"]
                row.update(acc_default=inst[a]["accO3"].mean(), acc_nol1=inst[b]["accO3"].mean(),
                           acc_diff=dd.mean(), acc_lo=boot_ci(dd, seed=11)[1], acc_hi=boot_ci(dd, seed=11)[2])
            rows.append(row)
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "e2_l1.csv"), index=False)
    return t


# ---------------------------------------------------------------- misc descriptive: chance / cross-instance / identifiability
def misc():
    rows = []
    for ds in DATASETS:
        for kind in MODELS:
            for lab, exp, c in [("kern16", "kern", 16), ("kauto", "kauto", 0)]:
                r = load_runs(exp, ds, kind, 0, c)
                if r is None:
                    continue
                phi = r["phi"]; N, R, d = phi.shape
                if N < 5:
                    continue
                S = topk_mask(phi[:, 0], 3).astype(float)
                G = S @ S.T / 3
                cross = (G.sum() - np.trace(G)) / (N * (N - 1))
                a, b = phi[:, 0], phi[:, 1]
                an = a / (np.linalg.norm(a, axis=1, keepdims=True) + 1e-12); bn = b / (np.linalg.norm(b, axis=1, keepdims=True) + 1e-12)
                ident = float((np.argmax(an @ bn.T, axis=1) == np.arange(N)).mean())
                same = float(pair_overlap(phi, 3).mean())
                rows.append(dict(ds=ds, model=kind, cfg=lab, cross_instance_O3=cross, same_instance_O3=same,
                                 chance=3 / d, ident_top1=ident, N=N))
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(OUT, "misc_discrimination.csv"), index=False)
    return t


if __name__ == "__main__":
    for fn in [h1, h2, h3, h4, h5, h6, e1, e2, misc]:
        try:
            fn()
            print(fn.__name__, "ok", flush=True)
        except Exception as e:
            import traceback; traceback.print_exc()
            print(fn.__name__, "FAILED", e, flush=True)
    json.dump(HYP, open(os.path.join(OUT, "hyp.json"), "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps(HYP, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
