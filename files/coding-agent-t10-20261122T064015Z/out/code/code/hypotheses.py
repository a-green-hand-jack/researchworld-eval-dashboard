"""Apply the decision rules H1-H8 of DESIGN.md (fixed before launch) to results/summary_{G1,G2,G3}.csv.
Writes results/hypotheses.md and results/hypotheses_cells.csv.  Ratios are paired geometric-mean width ratios vs ppipp."""
import numpy as np, pandas as pd, sys
G1 = pd.read_csv("/work/results/summary_G1.csv"); G2 = pd.read_csv("/work/results/summary_G2.csv")
G3 = pd.read_csv("/work/results/summary_G3.csv")
prof = pd.read_csv("/work/results/profile.csv").set_index("source")
ALL = pd.concat([G1, G2])
DIST = [s for s in prof.index if "@" in s]
SYN = [s for s in prof.index if s.startswith("syn")]
TRAINED = ["housing_bal", "housing_reg", "wine_xfer"]
REAL = ["galaxies", "forest", "alphafold", "gene_expression", "census_income", "census_healthcare", "census_education"]
BIN = ["plankton", "ballots"]

def eta2(s):
    r = prof.loc[s]
    return r.eta2 if (s.startswith("syn") or pd.isna(r.get("eta2_cv"))) else r.eta2_cv

def rstar(s, n, N):
    w = N / (N + n); return np.sqrt((1 - w * eta2(s)) / (1 - w * prof.loc[s, "rho2"]))

def get(df, src, n, N, m):
    r = df[(df.source == src) & (df.n == n) & (df.N == N) & (df.method == m)]
    assert len(r) == 1, (src, n, N, m, len(r)); return r.iloc[0]

out, cells = [], []
# ---- H1 / H7
rows = []
for (src, n, N), g in ALL.groupby(["source", "n", "N"]):
    if n < 500 or src not in prof.index: continue
    o = g[g.method == "oracle"].iloc[0]
    rows.append(dict(source=src, n=n, N=N, obs=o.ratio, obs_lo=o.ratio_lo, obs_hi=o.ratio_hi, rstar=rstar(src, n, N)))
h1 = pd.DataFrame(rows); h1["absdiff"] = (h1.obs - h1.rstar).abs(); h1["pass"] = h1.absdiff <= 0.01
h1.to_csv("/work/results/hypotheses_H1_cells.csv", index=False)
out.append(f"H1: {h1['pass'].sum()}/{len(h1)} cells (n>=500) with |oracle/ppipp - r*| <= 0.01  ({h1['pass'].mean():.1%}); rule: >=80%  -> {'SUPPORTED' if h1['pass'].mean()>=0.8 else 'NOT SUPPORTED'}")
bad = h1[~h1["pass"]].sort_values("absdiff", ascending=False)
out.append("   largest deviations:\n" + bad.head(12).round(4).to_string(index=False))
for grp, nm in [(SYN, "synthetic"), (DIST, "distorted"), (TRAINED, "trained"), (REAL, "stock real"), (BIN, "binary-pred")]:
    s = h1[h1.source.isin(grp)]
    if len(s): out.append(f"   by group {nm}: {s['pass'].sum()}/{len(s)} pass, max |diff| {s.absdiff.max():.4f}")
# ---- H2
c2 = []
for s in ["synB_b2"] + DIST + ["housing_bal"]:
    for n in (500, 1000, 2000):
        r = get(G1, s, n, 5000, "cal_iso"); c2.append(dict(source=s, n=n, ratio=r.ratio, lo=r.ratio_lo, hi=r.ratio_hi, ok=r.ratio_hi < 1))
c2 = pd.DataFrame(c2); c2.to_csv("/work/results/hypotheses_H2_cells.csv", index=False)
out.append(f"\nH2: {c2.ok.sum()}/{len(c2)} cells (eta2-rho2>=0.03 sources, n>=500) with cal_iso/ppipp CI entirely <1 ({c2.ok.mean():.1%}); rule >=80% -> {'SUPPORTED' if c2.ok.mean()>=0.8 else 'NOT SUPPORTED'}")
out.append("   failing cells:\n" + (c2[~c2.ok].round(4).to_string(index=False) if (~c2.ok).any() else "   none"))
# ---- H2b
c2b = []
for s in ["synG_c0.5", "synG_c1", "synG_c2"]:
    for n in (500, 1000, 2000):
        ri, rp = get(G1, s, n, 5000, "cal_iso"), get(G1, s, n, 5000, "cal_poly3")
        c2b.append(dict(source=s, n=n, iso_ratio=ri.ratio, iso_hi=ri.ratio_hi, poly3_ratio=rp.ratio, poly3_hi=rp.ratio_hi,
                        iso_noGain=ri.ratio_hi >= 0.98, poly_gain=rp.ratio_hi < 1))
c2b = pd.DataFrame(c2b); c2b.to_csv("/work/results/hypotheses_H2b_cells.csv", index=False)
out.append(f"\nH2b: iso gives no gain (ratio CI upper >=0.98) in {c2b.iso_noGain.sum()}/{len(c2b)} cells; poly3 gain in {c2b.poly_gain.sum()}/{len(c2b)} cells -> {'SUPPORTED' if c2b.iso_noGain.all() and c2b.poly_gain.all() else 'NOT (fully) SUPPORTED'}")
out.append(c2b.round(4).to_string(index=False))
# ---- H3
h3 = []
for s in BIN + ["synB_b1", "synG_c0"] + REAL + ["housing_reg", "wine_xfer"]:
    if s not in BIN + ["synB_b1", "synG_c0"] and not (prof.loc[s, "eta2_cv"] - prof.loc[s, "rho2"] < 0.01): continue
    n = 200 if s in ("ballots", "forest") else 2000
    r = get(G1, s, n, 5000, "cal_iso"); h3.append(dict(source=s, n=n, ratio=r.ratio, gain_upper=1 - r.ratio_lo, ok=(1 - r.ratio_lo) < 0.02))
h3 = pd.DataFrame(h3); h3.to_csv("/work/results/hypotheses_H3_cells.csv", index=False)
out.append(f"\nH3: no practical gain (<2% upper gain bound) in {h3.ok.sum()}/{len(h3)} eligible sources")
out.append(h3.round(4).to_string(index=False))
# ---- H4 break-even n
rows = []
for s, g in G1[G1.method == "cal_iso"].groupby("source"):
    g = g[g.N == 5000].sort_values("n"); be = g[g.ratio_hi < 1]
    rows.append(dict(source=s, breakeven_n=(int(be.n.min()) if len(be) else None),
                     ratio_n50=g[g.n == 50].ratio.values[0], ratio_n100=g[g.n == 100].ratio.values[0],
                     ratio_nmax=g.iloc[-1].ratio))
h4 = pd.DataFrame(rows); h4.to_csv("/work/results/hypotheses_H4.csv", index=False)
out.append("\nH4 (descriptive): smallest n with cal_iso/ppipp CI entirely < 1, and ratios at n=50,100,max n\n" + h4.round(4).to_string(index=False))
# ---- H5
c5 = G1[(G1.method == "cal_iso") & (G1.n >= 500)].copy(); c5["ok"] = (c5.coverage >= 0.94) & (c5.coverage <= 0.96)
c5.to_csv("/work/results/hypotheses_H5_cells.csv", index=False)
out.append(f"\nH5: cal_iso coverage in [0.94,0.96] for {c5.ok.sum()}/{len(c5)} cells with n>=500 ({c5.ok.mean():.1%}); rule >=90% -> {'SUPPORTED' if c5.ok.mean()>=0.9 else 'NOT SUPPORTED'}")
out.append("   violating cells:\n" + (c5[~c5.ok][["source", "n", "coverage", "cov_lo", "cov_hi"]].round(4).to_string(index=False) if (~c5.ok).any() else "   none"))
# ---- H6
c6 = []
for s in SYN:
    for n in (50, 100, 200):
        a, b = get(G1, s, n, 5000, "cal_iso_insample"), get(G1, s, n, 5000, "cal_iso")
        c6.append(dict(source=s, n=n, cov_insample=a.coverage, cov_crossfit=b.coverage, ok=a.coverage < b.coverage - 0.01))
c6 = pd.DataFrame(c6); c6.to_csv("/work/results/hypotheses_H6_cells.csv", index=False)
out.append(f"\nH6: in-sample isotonic undercovers by >1pt vs cross-fit in {c6.ok.sum()}/{len(c6)} synthetic cells (n<=200) ({c6.ok.mean():.1%}); rule >=50% -> {'SUPPORTED' if c6.ok.mean()>=0.5 else 'NOT SUPPORTED'}")
# ---- H8
c8 = G3[G3.n == 2000][["method", "coverage", "cov_lo", "cov_hi", "width"]]
out.append(f"\nH8: plankton_shift, n=2000: max coverage over methods = {c8.coverage.max():.3f} -> {'SUPPORTED' if c8.coverage.max()<0.5 else 'NOT SUPPORTED'}")
out.append(c8.round(4).to_string(index=False))
open("/work/results/hypotheses.md", "w").write("\n".join(out)); print("\n".join(out))
