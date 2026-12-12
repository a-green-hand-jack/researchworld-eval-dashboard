"""Second stage: scaling fits, equal-compute test, budget needed, margin curves, d-trend, model table.
Reads runs (npz) through analyze.Store and the tables written by analyze.py.
    python3 analyze_grid.py <runs_dir> <out_dir>      (out_dir already holds cells.csv, instances.csv)
"""
import os, sys, glob, pickle, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import metrics as M, plan as PL, analyze as A
from sklearn.isotonic import IsotonicRegression

EPS0 = M.EPS0


def models_table(work="/hutian/work/models"):
    rows = []
    for f in sorted(glob.glob(f"{work}/*.pkl")):
        p = pickle.load(open(f, "rb")); r = dict(p["report"]); r["fast_path_max_abs_diff"] = p["fastdiff"]; rows.append(r)
    return pd.DataFrame(rows)


def scaling(cells, inst, nboot=2000):
    """Variance of the estimate across runs vs budget, per (dataset, model, explainer) on the grid table (first 40 instances)."""
    g = cells[cells.table == "grid"]; rows = []
    for (ds, model, expl), c in g.groupby(["dataset", "model", "explainer"]):
        c = c.sort_values("m_eff"); pts = []
        for _, r in c.iterrows():
            it = inst[(inst.table == "grid") & (inst.dataset == ds) & (inst.model == model) & (inst.explainer == expl) & (inst.m == r.m)]
            pts.append((r, it.set_index("instance")))
        common = sorted(set.intersection(*[set(p[1].index) for p in pts]))
        if len(common) < 10 or len(pts) < 4: continue
        V = np.stack([p[1].loc[common, "var_runs"].values for p in pts], 1)            # (n, G)
        Vrel = np.stack([(p[1].loc[common, "var_runs"] / p[1].loc[common, "norm_mean"] ** 2).values for p in pts], 1)
        mrand = np.array([p[0].m_eff * p[0].frac_random_budget for p in pts]); mtot = np.array([p[0].m_eff for p in pts], float)
        for g_, (r, _) in enumerate(pts):
            rows.append(dict(row_type="point", dataset=ds, model=model, explainer=expl, m=int(r.m), m_eff=int(r.m_eff), m_random=float(mrand[g_]),
                             regime=r.regime, frac_random_budget=r.frac_random_budget, N=len(common), R=int(r.R),
                             var_runs_mean=float(V[:, g_].mean()), var_runs_rel_mean=float(Vrel[:, g_].mean())))
        d_ = int(pts[0][0].d); meff = np.array([p[0].m_eff for p in pts], float)
        lowd = ds in ("pima", "acs_income") and expl == "kernel"     # m approaches the enumeration size: finite-population regime
        for fit_set, ok in (("all_points", mrand > 0), ("m_ge_2d", (mrand > 0) & (meff >= 2 * d_))):
            for name, x in (("m_random", mrand), ("m_total", mtot)):
                if ok.sum() < 4: continue
                b, lo, hi = M.fit_slope_boot(x[ok], V[:, ok], nboot=nboot)
                br, lor, hir = M.fit_slope_boot(x[ok], Vrel[:, ok], nboot=nboot)
                rows.append(dict(row_type="fit", dataset=ds, model=model, explainer=expl, x_axis=name, fit_set=fit_set,
                                 fit_domain="low_d_finite_population" if lowd else "power_law_domain", n_points=int(ok.sum()), N=len(common),
                                 m_min=float(x[ok].min()), m_max=float(x[ok].max()), exponent=b, exponent_lo=lo, exponent_hi=hi,
                                 exponent_rel=br, exponent_rel_lo=lor, exponent_rel_hi=hir, consistent_with_minus1=int(lo <= -1 <= hi)))
    return pd.DataFrame(rows)


def equal_compute(S, cells, tol=0.05):
    """One run at budget m vs the mean of k runs at m/k (same total cost), compared by the primary metric on the same instances."""
    out = []
    g = cells[cells.table == "grid"]
    for (ds, model, expl), c in g.groupby(["dataset", "model", "explainer"]):
        c = c.sort_values("m_eff")
        for _, big in c.iterrows():
            for k in (2, 4):
                tgt = big.m_eff / k
                cand = c[(c.m_eff - tgt).abs() <= tol * tgt]
                if cand.empty: continue
                small = cand.iloc[0]
                gb = S.get((ds, model, expl, int(big.m), "prob"), int(big.R), 0, PL.N_GRID)
                gs = S.get((ds, model, expl, int(small.m), "prob"), int(small.R), 0, PL.N_GRID)
                if gb is None or gs is None: continue
                common = sorted(set(gb[0]) & set(gs[0]))
                if len(common) < 10: continue
                pb, ps = [], []
                for i in common:
                    vb = gb[1][list(gb[0]).index(i)]; vs = gs[1][list(gs[0]).index(i)]
                    G = vs.shape[0] // k
                    avg = vs[:G * k].reshape(G, k, -1).mean(1)
                    pb.append(M.instance_pair_agreement(vb, (EPS0,))[0][EPS0]); ps.append(M.instance_pair_agreement(avg, (EPS0,))[0][EPS0])
                pb, ps = np.array(pb), np.array(ps); lo, hi = M.boot_ci_diff(pb, ps)
                out.append(dict(dataset=ds, model=model, explainer=expl, k=k, m_single=int(big.m), m_eff_single=int(big.m_eff), m_part=int(small.m),
                                m_eff_part=int(small.m_eff), d=int(big.d), N=len(common), R_single=int(big.R), groups_G=int(G),
                                frac_random_single=big.frac_random_budget, frac_random_part=small.frac_random_budget,
                                n_enum_part=int(small.n_enumerated), regime_single=big.regime, regime_part=small.regime,
                                p_single=float(pb.mean()), p_avg=float(ps.mean()), diff=float(pb.mean() - ps.mean()), diff_lo=lo, diff_hi=hi,
                                winner="single" if lo > 0 else ("averaged" if hi < 0 else "none_detected")))
    return pd.DataFrame(out)


def budget_needed(cells, thr=M.THR0):
    rows = []
    g = cells[cells.table == "grid"]
    for (ds, model, expl), c in g.groupby(["dataset", "model", "explainer"]):
        c = c.sort_values("m_eff").reset_index(drop=True); ok = (c.p_agree >= thr).values
        first = None
        for a in range(len(c)):
            if ok[a:].all(): first = a; break
        dd = c[c.is_default == 1]
        rows.append(dict(dataset=ds, model=model, explainer=expl, d=int(c.d.iloc[0]), n_points=len(c), N=int(c.N.min()),
                         m_eff_needed=(int(c.m_eff[first]) if first is not None else np.nan),
                         needed_regime=(c.regime[first] if first is not None else ""),
                         reached_within_grid=int(first is not None), max_m_eff=int(c.m_eff.max()), p_at_max=float(c.p_agree.iloc[-1]),
                         p_at_default=float(dd.p_agree.iloc[0]) if len(dd) else np.nan, default_m_eff=int(dd.m_eff.iloc[0]) if len(dd) else np.nan,
                         threshold=thr, eps=EPS0))
    return pd.DataFrame(rows)


def _crossing(x, p, thr, rng, nboot=1000):
    """Smallest margin at which an isotonic (increasing) fit of agreement on margin reaches thr; CI by instance bootstrap."""
    def cross(xs, ps):
        o = np.argsort(xs); f = IsotonicRegression(increasing=True, out_of_bounds="clip").fit(xs[o], ps[o])
        grid = np.linspace(0, 1, 201); y = f.predict(grid); idx = np.where(y >= thr)[0]
        return float(grid[idx[0]]) if len(idx) else np.nan
    c = cross(x, p); n = len(x); bs = []
    for _ in range(nboot):
        j = rng.integers(0, n, n); bs.append(cross(x[j], p[j]))
    bs = np.array(bs); fin = bs[~np.isnan(bs)]
    return c, (float(np.quantile(fin, .025)) if len(fin) > 20 else np.nan), (float(np.quantile(fin, .975)) if len(fin) > 20 else np.nan), float(np.isnan(bs).mean())


def margin_curves(inst, cells, nbins=8, seed=0):
    """P(agree) vs margin, headline (random-sample) instances, non-enumerated black-box cells pooled per explainer, and per cell."""
    h = inst[(inst.table == "headline") & (inst.instance_set == "random")].merge(
        cells[cells.table == "headline"][["dataset", "model", "explainer", "m", "regime", "model_class", "d"]], on=["dataset", "model", "explainer", "m"])
    h = h[(h.model_class == "blackbox") & (h.regime != "enumerated")]
    rows, cross = [], []; rng = np.random.default_rng(seed)
    for mtype, col in (("reference_or_mean", "margin_mean"), ("single_run", "margin_single")):
        for expl, g in h.groupby("explainer"):
            q = pd.qcut(g[col], nbins, duplicates="drop")
            for b, gg in g.groupby(q, observed=True):
                lo, hi = M.boot_ci(gg[f"p_{EPS0}"].values)
                rows.append(dict(scope="pooled", dataset="all", model="all", explainer=expl, margin_type=mtype, bin_lo=b.left, bin_hi=b.right,
                                 margin_mean=float(gg[col].mean()), n=len(gg), p_agree=float(gg[f"p_{EPS0}"].mean()), ci_lo=lo, ci_hi=hi))
            c, clo, chi, fnan = _crossing(g[col].values, g[f"p_{EPS0}"].values, M.THR0, rng)
            cross.append(dict(scope="pooled", explainer=expl, margin_type=mtype, n=len(g), margin_at_095=c, lo=clo, hi=chi, frac_boot_not_reached=fnan))
    # ---- stratified set: fixed strata on the screening margin (independent of the scored runs), black-box cells, all explainers
    st = inst[inst.table == "stratified"]
    if len(st):
        edges = PL.MARGIN_EDGES
        for scope, col, grp in (("stratified_by_screen_margin", "margin_screen", ["explainer"]),
                                ("stratified_by_screen_margin_per_dataset", "margin_screen", ["dataset", "explainer"]),
                                ("stratified_by_plugin_margin", "margin_mean", ["explainer"])):
            for key, g in st.groupby(grp):
                key = key if isinstance(key, tuple) else (key,); kv = dict(zip(grp, key))
                for lo_, hi_ in zip(edges[:-1], edges[1:]):
                    gg = g[(g[col] >= lo_) & (g[col] < hi_)]
                    if len(gg) < 3: continue
                    lo, hi = M.boot_ci(gg[f"p_{EPS0}"].values)
                    rows.append(dict(scope=scope, dataset=kv.get("dataset", "all"), model="all", explainer=kv["explainer"], margin_type=col, bin_lo=lo_, bin_hi=min(hi_, 1.0),
                                     margin_mean=float(gg[col].mean()), n=len(gg), p_agree=float(gg[f"p_{EPS0}"].mean()), ci_lo=lo, ci_hi=hi))
            if scope == "stratified_by_plugin_margin":
                for expl, g in st.groupby("explainer"):
                    c, clo, chi, fnan = _crossing(g[col].values, g[f"p_{EPS0}"].values, M.THR0, rng)
                    cross.append(dict(scope="stratified+plugin", explainer=expl, margin_type=col, n=len(g), margin_at_095=c, lo=clo, hi=chi, frac_boot_not_reached=fnan))
    return pd.DataFrame(rows), pd.DataFrame(cross)


def dtrend(cells):
    """Nested wide-ACS task: acs_income (d=10), acs_wide20/40/60 at default, per model and explainer, with the pre-stated rule."""
    h = cells[(cells.table == "headline") & cells.dataset.isin(["acs_income", "acs_wide20", "acs_wide40", "acs_wide60"])]
    rows = []
    for (model, expl), g in h.groupby(["model", "explainer"]):
        g = g.sort_values("d")
        for _, r in g.iterrows():
            rows.append(dict(model=model, explainer=expl, dataset=r.dataset, d=int(r.d), regime=r.regime, p_agree=r.p_agree, ci_lo=r.ci_lo, ci_hi=r.ci_hi, N=int(r.N), verdict=r.verdict))
    t = pd.DataFrame(rows)
    rule = []
    for (model, expl), g in t.groupby(["model", "explainer"]):
        a = g[g.dataset == "acs_wide20"]; b = g[g.dataset == "acs_wide60"]
        if len(a) and len(b): rule.append(dict(model=model, explainer=expl, p_d20=a.p_agree.iloc[0], p_d60=b.p_agree.iloc[0],
                                               rule_met=int(b.ci_hi.iloc[0] < a.ci_lo.iloc[0]), in_pre_stated_rule=int(expl in ("kernel", "perm"))))
    return t, pd.DataFrame(rule)


def redraw_vs_fixed(inst):
    """Paired comparison on the same instances: agreement with the background redrawn at every run vs the fixed background."""
    rows = []
    r = inst[inst.table == "redrawn"]
    for (ds, model, expl), g in r.groupby(["dataset", "model", "explainer"]):
        base = expl[:-3]
        f = inst[(inst.table == "headline") & (inst.dataset == ds) & (inst.model == model) & (inst.explainer == base)]
        a = g.set_index("instance")[f"p_{EPS0}"]; b = f.set_index("instance")[f"p_{EPS0}"]
        common = sorted(set(a.index) & set(b.index))
        if len(common) < 10: continue
        pa, pb = a.loc[common].values, b.loc[common].values; lo, hi = M.boot_ci_diff(pa, pb)
        rows.append(dict(dataset=ds, model=model, explainer=base, N=len(common), R=10, p_redrawn=float(pa.mean()), p_fixed=float(pb.mean()),
                         diff=float(pa.mean() - pb.mean()), diff_lo=lo, diff_hi=hi,
                         winner="fixed_higher" if hi < 0 else ("redrawn_higher" if lo > 0 else "none_detected"), eps=EPS0))
    return pd.DataFrame(rows)


def main(runs_dir, out):
    cells = pd.read_csv(f"{out}/cells.csv"); inst = pd.read_csv(f"{out}/instances.csv"); S = A.Store(runs_dir)
    models_table().to_csv(f"{out}/models.csv", index=False)
    scaling(cells, inst).to_csv(f"{out}/scaling.csv", index=False)
    equal_compute(S, cells).to_csv(f"{out}/equal_compute.csv", index=False)
    budget_needed(cells).to_csv(f"{out}/budget_needed.csv", index=False)
    mc, cr = margin_curves(inst, cells); mc.to_csv(f"{out}/margin_curve.csv", index=False); cr.to_csv(f"{out}/margin_crossing.csv", index=False)
    redraw_vs_fixed(inst).to_csv(f"{out}/redraw_vs_fixed.csv", index=False)
    t, rule = dtrend(cells); t.to_csv(f"{out}/dtrend.csv", index=False); rule.to_csv(f"{out}/dtrend_rule.csv", index=False)
    print("done")


if __name__ == "__main__":
    main(*sys.argv[1:3])
