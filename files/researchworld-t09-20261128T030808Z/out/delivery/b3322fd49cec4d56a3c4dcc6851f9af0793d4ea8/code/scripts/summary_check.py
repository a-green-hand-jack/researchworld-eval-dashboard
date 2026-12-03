"""Numbers quoted by results/SUMMARY.md that no printed check reports: the iid and design-variance checks (H1, H1b), the
match to the exact projection bias (H2), the bias share by noise (C2), the regression-vs-HT crossover (H8), the flexible
models (H3) and Table 1 of the outline (methods by mechanism). Read-only on cells.csv; the printed checks (H5, H6 to H9,
the H1' collapse) keep their own scripts.

Usage: python3 scripts/summary_check.py RESULTS_DIR > RESULTS_DIR/summary_numbers.txt
Labels: measured = a cell's Monte Carlo estimate; derived = a formula of the design or of noise-free runs (iid leverage,
sandwich, exact projection bias); exploratory = not pre-registered (said in its header).
"""

import sys

import numpy as np
import pandas as pd

MECHS = ["linear", "interaction", "saturating", "sigmoid", "two_hop", "equilibrium"]
MISSPEC = ["saturating", "sigmoid", "two_hop", "equilibrium"]


def loglog_slope(x, y):
    return np.polyfit(np.log10(x), np.log10(y), 1)[0]


def ratio_line(label, r):
    print(f"{label}: cells {len(r)}; min {r.min():.3f}, median {r.median():.3f}, max {r.max():.3f}")


def h1(c):
    print("[derived] H1 iid slice: sigma 1, linear, Bernoulli, n = 2000 degree graphs; sd / pred_sd_iid (leverage formula)")
    for m in ("REG-L", "REG-A"):
        g = c[(c.suite == "degree") & (c.sigma == 1) & (c.mech == "linear") & (c.method == m) & c.graph.str.endswith("_n2000")]
        ratio_line(f"  {m}", g.sd / g.pred_sd_iid)
    print("[measured] H1 log-slope in n, linear, sigma 1, p = 0.5, sbm_sparse (main n = 2000; size sweep n = 500, 8000)")
    for m in ("REG-L", "REG-A"):
        g = c[c.suite.isin(["main", "size"]) & c.graph.str.startswith("sbm_sparse") & (c.mech == "linear") & (c.sigma == 1)
              & (c.p == 0.5) & (c.gamma == 1) & (c.method == m)].sort_values("n")
        print(f"  {m}: " + ", ".join(f"n={r.n} rmse {r.rmse:.4f}" for r in g.itertuples()))
        print(f"  {m}: log-slope of rmse in n {loglog_slope(g.n, g.rmse):.3f} (expected -0.5)")
    print("[measured] H1 log-slope in d, linear, sigma 1, p = 0.5, REG-L, rr graphs (n = 2000) by mean degree")
    g = c[(c.suite == "degree") & (c.sigma == 1) & (c.mech == "linear") & (c.p == 0.5) & (c.method == "REG-L")
          & c.graph.str.startswith("rr_") & c.graph.str.endswith("_n2000")].sort_values("d_mean")
    print("  " + ", ".join(f"d={int(r.d_mean)} sd {r.sd:.4f}" for r in g.itertuples()))
    print(f"  log-slope of sd in d, d = 5 to 80: {loglog_slope(g.d_mean, g.sd):.3f}; "
          f"d = 10 to 80: {loglog_slope(g[g.d_mean >= 10].d_mean, g[g.d_mean >= 10].sd):.3f} (expected about +0.5)")


def h1b(c):
    print("[measured] H1b HC1 understatement, sigma 0, misspecified mechanisms, Bernoulli; REG-A and REG-L")
    z = c[(c.sigma == 0) & c.mech.isin(MISSPEC) & c.method.isin(["REG-A", "REG-L"]) & c.suite.isin(["degree", "variance"])
          & (c.design == "bernoulli")].dropna(subset=["se_hc_rms"])
    ratio_line("  design SD / HC1 RMS SE (1 = HC1 right)", z.sd / z.se_hc_rms)
    for mech in MISSPEC:
        g = z[z.mech == mech]
        print(f"  {mech:12s} design SD / HC1 RMS SE: median {(g.sd / g.se_hc_rms).median():.2f}")
    print("[derived] H1b sandwich total, sigma 1, misspecified mechanisms: measured SD / sqrt(HC1 RMS^2 + design SD^2)")
    s = c[(c.sigma == 1) & c.mech.isin(MISSPEC) & c.method.isin(["REG-A", "REG-L"]) & c.suite.isin(["degree", "variance"])
          & (c.design == "bernoulli")].dropna(subset=["pred_sd_sandwich"])
    ratio_line("  REG-A and REG-L together, measured SD / sandwich prediction (1 = sandwich right)", s.sd / s.pred_sd_sandwich)
    ratio_line("  iid leverage alone, measured SD / iid formula (1 = iid right)", s.sd / s.pred_sd_iid)


def h2(c):
    print("[derived] H2 exact projection bias: measured bias (sigma > 0) against the noise-free design mean; linear estimators")
    print("  (REG-A, REG-L, REG-Q, REG-O, DM; the exposure estimators' noise-free means are not compared, see the header)")
    m = c[c.suite.isin(["main", "robust", "variance", "degree"]) & (c.sigma > 0) & c.bias_pred_exact.notna()
          & c.method.isin(["REG-A", "REG-L", "REG-Q", "REG-O", "DM"])].copy()
    m["z"] = (m.bias - m.bias_pred_exact) / np.sqrt(m.bias_mcse ** 2 + m.bias_pred_exact_mcse ** 2)
    m["gap"] = (m.bias - m.bias_pred_exact).abs()
    print(f"  cells {len(m)}; |z| > 3: {int((m.z.abs() > 3).sum())} (about {0.0027 * len(m):.0f} expected under normal tails)")
    for suite, g in m.groupby("suite"):
        print(f"  {suite:10s} cells {len(g):5d}, |z| > 3: {int((g.z.abs() > 3).sum()):4d}, max |bias - projection| {g.gap.max():.4f}")
    # The z-test assumes a near-normal mean; cells with a design SD above 1 (heavy-tailed draws, REG-Q at the extreme p
    # and high d) are listed apart and not used for the H2 statement.
    for meth, g in m.groupby("method"):
        calm = g[g.sd <= 1]
        print(f"  {meth:6s} cells {len(g):5d} (sd > 1: {int((g.sd > 1).sum()):4d}); |z| > 3 among sd <= 1: "
              f"{int((calm.z.abs() > 3).sum())} of {len(calm)}; max gap among sd <= 1 {calm.gap.max():.4f}")
    print("[derived] H2 plateau in n: projection bias of the degree graphs at n = 2000 and n = 5000 (rr and er, d = 40), sigma 0 rows")
    p = c[(c.suite == "degree") & (c.sigma == 0)].dropna(subset=["bias_pred_exact"])
    for mech in MECHS:
        a = p[(p.mech == mech) & (p.p == 0.5) & (p.method == "REG-A") & p.graph.str.contains("_d40_")]
        if len(a):
            print(f"  {mech:12s} " + ", ".join(f"{r.graph} {r.bias_pred_exact:.4f}" for r in a.sort_values("graph").itertuples()))
        else:
            print(f"  {mech:12s} not in the projection suite")


def c2(c):
    print("[measured] C2 bias share bias^2 / (bias^2 + sd^2), REG-A, gamma 1, over the cells of each setting (graphs x p);")
    print("  dominated = |bias| >= sd; zero-SD cells (no design variance, the linear model at sigma 0) are counted as trivial")
    rows = []
    for label, suite, sigma, p in [("main, sigma 1", "main", 1, None), ("variance, sigma 0", "variance", 0, None),
                                   ("robust, sigma 3", "robust", 3, 0.5)]:
        g = c[(c.suite == suite) & (c.sigma == sigma) & (c.gamma == 1) & (c.method == "REG-A")]
        if p is not None:
            g = g[g.p == p]
        for mech in MECHS:
            h = g[g.mech == mech]
            t = int((h.sd == 0).sum())
            h = h[h.sd > 0].assign(share=lambda k: k.bias ** 2 / (k.bias ** 2 + k.sd ** 2),
                                   dom=lambda k: k.bias.abs() >= k.sd)
            if len(h) or t:
                rows.append(dict(setting=label, mech=mech, cells=len(h), trivial=t, share=h.share.mean(),
                                 dominated=int(h.dom.sum())))
    print(pd.DataFrame(rows).round(3).to_string(index=False))


def h8(c):
    print("[measured] H8 crossover, sigma 1, degree graphs (n = 2000): RMSE by mean degree at p = 0.5, all rows")
    g = c[(c.suite == "degree") & (c.sigma == 1) & (c.p == 0.5) & c.graph.str.endswith("_n2000")]
    cols = {"REG-A": "REG-A", "REG-L": "REG-L", "REG-Q": "REG-Q", "DM": "DM"}
    for mech in MECHS:
        h = g[g.mech == mech]
        rows = []
        for graph, k in h.groupby("graph"):
            rec = {"graph": graph, "d": int(k.d_mean.iloc[0])}
            for lab, m in cols.items():
                rec[lab] = k.loc[k.method == m, "rmse"].iloc[0]
            q = k.ht_rule_q.iloc[0]
            for lab, sel in [("HT_decl", f"HT-q{q:.1f}"), ("HAJ_decl", f"HAJ-q{q:.1f}")]:
                rec[lab] = k.loc[k.method == sel, "rmse"].iloc[0] if (not np.isnan(q)) else np.nan
            rec["HT_orc"] = k.loc[(k.method.str.startswith("HT-")) & (k.ht_oracle == 1), "rmse"].iloc[0]
            rec["HT_undef"] = 1 - k.loc[k.method == f"HT-q{q:.1f}", "n_valid"].iloc[0] / k.n_rep.iloc[0] if not np.isnan(q) else np.nan
            rows.append(rec)
        t = pd.DataFrame(rows).sort_values("d")
        print(f"  {mech}")
        print(t.round(4).to_string(index=False))


def h8_cross(c):
    print("[measured] H8 crossover degree: smallest mean degree at which the oracle HT rmse is below REG-A (sigma 1, n = 2000)")
    g = c[(c.suite == "degree") & (c.sigma == 1) & c.graph.str.endswith("_n2000")]
    for mech in MECHS:
        out = []
        for p in sorted(g.p.unique()):
            hit = []
            for graph, k in g[(g.mech == mech) & (g.p == p)].groupby("graph"):
                ht = k.loc[(k.method.str.startswith("HT-")) & (k.ht_oracle == 1), "rmse"]
                ra = k.loc[k.method == "REG-A", "rmse"]
                if len(ht) and len(ra) and ht.iloc[0] < ra.iloc[0]:
                    hit.append((int(k.d_mean.iloc[0]), graph.split("_")[0]))
            out.append(f"p={p}: " + (str(min(hit)[0]) if hit else "none"))
        print(f"  {mech:12s} " + "; ".join(out))


def h3(c):
    print("[measured] H3 flexible models: RMSE ratio to REG-L, sigma 1, gamma 1 (degree graphs at p = 0.5; main at every p)")
    d = c[(c.suite == "degree") & (c.sigma == 1) & (c.p == 0.5) & c.graph.str.endswith("_n2000") & c.method.isin(["REG-L", "REG-Q"])]
    wide = d.pivot_table(index=["graph", "mech", "d_mean"], columns="method", values="rmse").reset_index()
    wide["ratio"] = wide["REG-Q"] / wide["REG-L"]
    for mech in MECHS:
        h = wide[wide.mech == mech]
        lo = h[h.d_mean <= 10].ratio
        hi = h[h.d_mean >= 20].ratio
        print(f"  REG-Q / REG-L {mech:12s} d 5-10: median {lo.median():.3f}; d 20-80: median {hi.median():.3f}")
    print("  design SD of REG-Q and REG-L, sigma 1, degree graphs with d >= 20 (n = 2000), median over graphs and mechanisms, by p:")
    e = c[(c.suite == "degree") & (c.sigma == 1) & c.graph.str.endswith("_n2000") & (c.d_mean >= 20) & c.method.isin(["REG-L", "REG-Q"])]
    sd = e.pivot_table(index=["graph", "mech", "p"], columns="method", values="sd").reset_index()
    for p, k in sd.groupby("p"):
        print(f"    p = {p}: REG-L {k['REG-L'].median():.3f}, REG-Q {k['REG-Q'].median():.3f} "
              f"(max {k['REG-Q'].max():.3f}); ratio of medians {k['REG-Q'].median() / k['REG-L'].median():.2f}")
    m = c[(c.suite == "main") & (c.sigma == 1) & (c.gamma == 1)]
    ml = m[m.method == "REG-ML"].set_index(["graph", "mech", "p"]).rmse
    lr = m[m.method == "REG-L"].set_index(["graph", "mech", "p"]).rmse
    r = (ml / lr).dropna().rename("REG-ML / REG-L").reset_index()
    print("  REG-ML / REG-L rmse by mechanism and p (median over the six main graphs):")
    print(r.pivot_table(index="mech", columns="p", values="REG-ML / REG-L", aggfunc="median").round(3).to_string())


def c4_undefined(c):
    print("[measured] C4 HT and HAJ undefined draws, sigma 1, degree graphs (n = 2000), by p: at the declared rule q and at the oracle q")
    print("  undefined share = 1 - n_valid / n_rep; no declared rule where no grid q qualifies (ht_rule_q empty)")
    h = c[(c.suite == "degree") & (c.sigma == 1) & c.graph.str.endswith("_n2000")].copy()
    for fam in ("HT", "HAJ"):
        f = h[h.method.str.startswith(f"{fam}-q")].assign(undef=lambda k: 1 - k.n_valid / k.n_rep,
                                                           q=lambda k: k.method.str.split("-q").str[1].astype(float))
        decl = f[f.q == f.ht_rule_q]
        orc = f[f.ht_oracle == 1]
        for p in sorted(f.p.unique()):
            parts = []
            for lab, k in (("declared", decl), ("oracle", orc)):
                k = k[k.p == p]
                if len(k):
                    parts.append(f"{lab} {len(k)} cells, undefined in {int((k.undef > 0).sum())} (max share {k.undef.max():.3f})")
                else:
                    parts.append(f"{lab} no cells")
            print(f"  {fam:4s} p = {p}: " + "; ".join(parts))


def h3_ml(c):
    print("[measured] H3 projection_ml suite: noise-free projection bias and design SD at p = 0.5, median over the six graphs")
    print("  (ba, sbm_dense, sbm_sparse, ws at n = 2000; ego_facebook n = 4039; stanford3 n = 11586)")
    print("  sd ratio: median over graphs where REG-L's sd is above 0 (it is exactly 0 for the linear mechanism)")
    g = c[(c.suite == "projection_ml") & (c.sigma == 0) & (c.p == 0.5) & c.method.isin(["REG-L", "REG-Q", "REG-ML"])]
    rows = []
    for mech in MECHS:
        h = g[g.mech == mech]
        rec = {"mech": mech}
        for m in ["REG-L", "REG-Q", "REG-ML"]:
            rec[f"|bias| {m}"] = h[h.method == m].bias.abs().median()
        for m in ["REG-L", "REG-ML"]:
            rec[f"sd {m}"] = h[h.method == m].sd.median()
        sd = h.pivot_table(index="graph", columns="method", values="sd")
        rec["sd ratio ML/L"] = (sd["REG-ML"] / sd["REG-L"]).replace(np.inf, np.nan).median()
        rows.append(rec)
    print(pd.DataFrame(rows).round(4).to_string(index=False))


def table1(c):
    print("[measured] Table 1 (outline C6): normalised RMSE, main suite, sigma 1, gamma 1, p = 0.5, median over six graphs")
    g = c[(c.suite == "main") & (c.sigma == 1) & (c.gamma == 1) & (c.p == 0.5)]
    rows = []
    for mech in MECHS:
        h = g[g.mech == mech]
        rec = {"mech": mech}
        for m in ["DM", "REG-A", "REG-L", "REG-Q", "REG-O", "REG-ML"]:
            k = h[h.method == m]
            rec[m] = k.nrmse.median()
        # the declared rule's q is set per graph (ht_rule_q), so each graph's Hajek row is the one at its own q
        hk = h[h.method.str.startswith("HAJ-q")]
        at_rule = np.isclose(hk.method.str.extract(r"HAJ-q([0-9.]+)")[0].astype(float), hk.ht_rule_q)
        rec["HAJ_decl"] = hk[at_rule].nrmse.median()
        rows.append(rec)
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    print("  Monte Carlo SE of the median is not printed; per-cell SEs are in cells.csv (rmse_mcse).")


def main(results_dir):
    c = pd.read_csv(f"{results_dir}/cells.csv")
    for f in (h1, h1b, h2, c2, h8_cross, h8, c4_undefined, h3, h3_ml, table1):
        f(c)
        print()


if __name__ == "__main__":
    main(sys.argv[1])
