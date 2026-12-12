"""H9 / C6(d): sensitivity bound from the exact kernel (grid e13b = e13 draws + bulk/tail split; PREREG.md addendum 2 B and addendum 4 A).
Writes results/summary/
  h9_cells.csv      per cell: measured bias, sd, exact projection bias (MC), kernel bias, I=int|K|, Taylor ratio, bounds, M*, class
  h9_coverage.csv   coverage (Wilson CI) and width of every interval, pooled by class x Z-tercile x regime
  h9_msweep.csv     coverage vs M (m x |b_g|) by class
  h9_breakdown.csv  breakdown curvature M*_0, M*_DM by graph family and Z-tercile (inside-the-class cells)."""
import argparse
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, ".")
sys.path.insert(0, "scripts")
INSIDE = ["linear", "convex", "convex-half", "concave", "het-direct"]
ap = argparse.ArgumentParser(); ap.add_argument("--partial", action="store_true"); ap.add_argument("--grid", default="e13b"); a = ap.parse_args()
if a.partial:
    from netgate.summ import load_partial
    df = load_partial(a.grid, "/hutian/work")
else:
    df = pd.read_parquet(f"results/raw/{a.grid}.parquet")
for _k in ("graph.n", "graph.d", "graph.q"):   # real graphs have no d (or n) key: a NaN key would silently drop their cells from every groupby
    df[_k] = df[_k].fillna(-1.0)
df["klass"] = np.where(df["tag"].isin(INSIDE), "inside", "violating")
df["gname"] = df["graph.kind"].astype(str)
p = df["design.p"]
df["s"] = np.sqrt(p * (1 - p) / df["d_hm"])
df["Zsum"] = 1 / df["s"]                                  # Z0 + Z1
SCALE = 2.0


def wilson(k, n, z=1.96):
    if n == 0:
        return np.nan, np.nan, np.nan
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return ph, c - h, c + h


cellk = ["graph.kind", "graph.n", "graph.d", "graph.q", "design.p", "tag"]
cells = df.groupby(cellk).agg(n_rep=("rep", "size"), tau=("tau", "first"), est=("REG-L", "mean"), sd=("REG-L", "std"),
                              bias_exact_mc=("REG-L_biaspred", "mean"), bias_kernel=("k_bias_exact", "mean"), I=("k_I", "mean"),
                              taylor_ratio=("k_taylor_ratio", "mean"), c_true=("k_c_true", "first"), M_A=("k_M_A", "median"),
                              M_B=("k_M_B", "median"), Zsum=("Zsum", "mean"), d_hm=("d_hm", "mean")).reset_index()
cells["bias"] = cells["est"] - cells["tau"]
cells["mc_se"] = cells["sd"] / np.sqrt(cells["n_rep"])
cells["klass"] = np.where(cells["tag"].isin(INSIDE), "inside", "violating")
cells["B_star_true"] = cells["c_true"] * cells["I"]                           # sharp bound at the cell's own curvature
cells["B_taylor_true"] = cells["c_true"] * (1 - 2 * cells["design.p"] + 2 * cells["design.p"] ** 2) / 2
cells["ratio_bstar_taylor"] = cells["B_star_true"] / cells["B_taylor_true"]
cells["holds_true"] = cells["bias"].abs() <= cells["B_star_true"] + 2 * cells["mc_se"]
cells["tight"] = cells["bias"].abs() / cells["B_star_true"].replace(0, np.nan)
cells.assign(**{_k: cells[_k].where(cells[_k] >= 0) for _k in ("graph.n", "graph.d", "graph.q")}).to_csv("results/summary/h9_cells.csv", index=False)
print("cells", len(cells), "replicates", len(df))
sp = cells[cells["tag"].isin(["linear", "convex", "convex-half", "concave", "threshold", "contagion"])]
print("\n(a) kernel bias vs MC exact projection bias (single-hop, homogeneous gamma): corr %.4f, median |diff| %.4f, max |diff| %.4f" % (
    np.corrcoef(sp["bias_kernel"], sp["bias_exact_mc"])[0, 1], (sp["bias_kernel"] - sp["bias_exact_mc"]).abs().median(), (sp["bias_kernel"] - sp["bias_exact_mc"]).abs().max()))
print("    kernel bias vs measured bias: corr %.4f" % np.corrcoef(sp["bias_kernel"], sp["bias"])[0, 1])
ins = cells[cells["klass"] == "inside"]
print("\n(b) inside class: share of cells with |bias| <= B*(M_true) + 2 MC-se: %.3f (n=%d); Taylor bound: %.3f" % (
    ins["holds_true"].mean(), len(ins), (ins["bias"].abs() <= ins["B_taylor_true"] + 2 * ins["mc_se"]).mean()))
print("    B*/Taylor (cell level): median %.3f, range %.3f-%.3f; |bias|/B* median %.3f" % (
    ins["ratio_bstar_taylor"].median(), ins["ratio_bstar_taylor"].min(), ins["ratio_bstar_taylor"].max(), ins["tight"].median()))
print(ins.groupby("design.p")[["ratio_bstar_taylor"]].median().T.round(3))
vio = cells[cells["tag"].isin(["threshold", "contagion"])]
print("    threshold/contagion: |bias| <= B*(M_true): %.3f" % (vio["bias"].abs() <= vio["B_star_true"] + 2 * vio["mc_se"]).mean())

# ---------------- coverage ----------------
df["Zbin"] = pd.qcut(df["Zsum"], 3, labels=["low Z", "mid Z", "high Z"])
cell_bias = df.groupby(cellk)["REG-L"].transform("mean") - df["tau"]
cell_sd = df.groupby(cellk)["REG-L"].transform("std")
df["regime"] = np.where(cell_bias.abs() <= 0.5 * cell_sd, "var-dominated", np.where(cell_bias.abs() > 2 * cell_sd, "bias-dominated", "between"))
ivs = {"iid": ("REG-L_se_iid",), "sandwich": ("REG-L_se",)}
rows = []


def add(label, lo, hi, g):
    cov = ((lo <= g["tau"]) & (g["tau"] <= hi)).to_numpy()
    for by, grp in [("all", None), ("Z", "Zbin"), ("regime", "regime")]:
        if grp is None:
            parts = [("all", np.ones(len(g), bool))]
        else:
            parts = [(str(v), (g[grp] == v).to_numpy()) for v in sorted(g[grp].astype(str).unique())]
        for pn, m in parts:
            if m.sum() == 0:
                continue
            ph, l, h = wilson(cov[m].sum(), m.sum())
            rows.append(dict(label=label, klass=g["klass"].iloc[0], by=by, part=pn, n=int(m.sum()), coverage=ph, lo=l, hi=h,
                             width_mean=float(((hi - lo).to_numpy()[m]).mean() / SCALE), width_median=float(np.median(((hi - lo).to_numpy()[m])) / SCALE)))


for kl, g in df.groupby("klass"):
    for nm, (col,) in ivs.items():
        add(f"plain-{nm}", g["REG-L"] - 1.96 * g[col], g["REG-L"] + 1.96 * g[col], g)
    for rule in ["A", "B"]:
        for se in ["sw", "iid"]:
            for kind in ["two", "sig", "tay"]:
                lo, hi = g[f"h9_{rule}_{se}_{kind}_lo"], g[f"h9_{rule}_{se}_{kind}_hi"]
                add(f"{rule}-{se}-{kind}", lo, hi, g)
cov = pd.DataFrame(rows)
cov.to_csv("results/summary/h9_coverage.csv", index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 30)
print("\ncoverage (all cells of the class) and mean width/scale:")
print(cov[cov["by"] == "all"].pivot(index="label", columns="klass", values=["coverage", "width_mean"]).round(3))
print("\nprimary interval A-sw-two by Z and regime:")
print(cov[(cov["label"] == "A-sw-two") & (cov["by"] != "all")][["klass", "by", "part", "n", "coverage", "lo", "hi", "width_mean"]].round(3).to_string(index=False))
# ---------------- M sweep ----------------
rows = []
for kl, g in df.groupby("klass"):
    for m in (0.5, 1, 2, 4, 8):
        lo, hi = g[f"h9_m{m:g}_lo"], g[f"h9_m{m:g}_hi"]
        c = ((lo <= g["tau"]) & (g["tau"] <= hi))
        ph, l, h = wilson(c.sum(), len(c))
        rows.append(dict(klass=kl, m=m, coverage=ph, lo=l, hi=h, width_mean=float((hi - lo).mean() / SCALE)))
ms = pd.DataFrame(rows); ms.to_csv("results/summary/h9_msweep.csv", index=False)
print("\ncoverage vs M = m*|b_g| (sandwich):\n", ms.round(3).to_string(index=False))
# ---------------- breakdown curvature ----------------
bd = df[df["klass"] == "inside"].groupby(["gname", "Zbin"], observed=True).agg(n=("rep", "size"), Mstar0_med=("k_Mstar0", "median"), MstarDM_med=("k_MstarDM", "median"),
                                                                                 c_true=("k_c_true", "median")).reset_index()
bd.to_csv("results/summary/h9_breakdown.csv", index=False)
print("\nbreakdown curvature M*_0 (median over replicates), inside-class cells:\n", bd.round(3).to_string(index=False))
frac = (df[df["klass"] == "inside"].assign(ok=lambda x: x["k_Mstar0"] > x["k_c_true"]).groupby(["gname"])["ok"].mean())
print("\nshare of replicates (inside class) where M*_0 exceeds the cell's true curvature (conclusion tau != 0 survives it):\n", frac.round(3).to_string())


# ================= addendum 4 A: M_in estimated, M_out = rho M_in assumed =================
if "k_Iin" in df:
    from cellid import cell_ids
    RHO = (0, 1, 2, 4, 8, 16)
    df["Z0"], df["Z1"] = df["design.p"] / df["s"], (1 - df["design.p"]) / df["s"]
    df["c_out_over_MB"] = df["k_cout"] / df["k_M_B"]
    rows = []
    for kl, g in df.groupby("klass"):
        for rule in "AB":
            for r in RHO:
                lo, hi = g[f"h9r_{rule}_rho{r}_lo"], g[f"h9r_{rule}_rho{r}_hi"]
                cov = ((lo <= g["tau"]) & (g["tau"] <= hi)).to_numpy()
                true_ = (g["k_cout"] <= r * g[f"k_M_{rule}"] + 1e-12).to_numpy()          # the assumed M_out is at least the truth in the tail
                for lab, m in (("all", np.ones(len(g), bool)), ("assumption_true", true_), ("assumption_false", ~true_)):
                    if m.sum():
                        ph, l, h = wilson(cov[m].sum(), m.sum())
                        rows.append(dict(klass=kl, rule=rule, rho=r, subset=lab, n=int(m.sum()), coverage=ph, lo=l, hi=h,
                                         width_mean=float(((hi - lo).to_numpy()[m]).mean() / SCALE)))
    rc = pd.DataFrame(rows); rc.to_csv("results/summary/h9_rho_coverage.csv", index=False)
    print("\ncoverage vs rho = M_out/M_in (M_in from data in the bulk), sandwich se:\n", rc[rc.subset == "all"].pivot_table(index=["rule", "rho"], columns="klass", values="coverage").round(3))
    print("\nsame, subset where the assumed M_out >= true tail curvature:\n", rc[rc.subset == "assumption_true"].pivot_table(index=["rule", "rho"], columns="klass", values=["coverage", "n"]).round(3))
    bk = []
    for nm in ("0", "DM"):
        for rule in "AB":
            c = f"k_rhostar{nm}_{rule}"
            x = df[df.klass == "inside"]
            v = x[c].replace([np.inf, -np.inf], np.nan)
            bk.append(dict(target=nm, rule=rule, share_bulk_alone_reaches=float((x[c] < 0).mean()), share_no_tail=float(np.isinf(x[c]) .mean()),
                           median=float(v[v >= 0].median()), q25=float(v[v >= 0].quantile(.25)), q75=float(v[v >= 0].quantile(.75)),
                           share_rho_le_1=float(((x[c] >= 0) & (x[c] <= 1)).mean()), share_rho_le_4=float(((x[c] >= 0) & (x[c] <= 4)).mean())))
    bk = pd.DataFrame(bk); bk.to_csv("results/summary/h9_rhostar.csv", index=False)
    print("\nbreakdown ratio rho* (inside-class replicates):\n", bk.round(3).to_string(index=False))
    byg = df[df.klass == "inside"].groupby(["gname", "Zbin"], observed=True).agg(rhostar0_B_med=("k_rhostar0_B", "median"), rhostar0_A_med=("k_rhostar0_A", "median"),
                                                                                   Iout_share=("k_Iout", lambda s: float(s.mean())), I=("k_I", "mean")).reset_index()
    byg.to_csv("results/summary/h9_rhostar_by_family.csv", index=False)
    # per-cell table for the figures (results/tidy/h9_cells.csv) and mean kernel (results/tidy/h9_kernel.csv)
    cellk2 = cellk
    agg = df.groupby(cellk2).agg(n_rep=("rep", "size"), tau=("tau", "first"), est=("REG-L", "mean"), sd=("REG-L", "std"), bias_exact_mc=("REG-L_biaspred", "mean"),
                                 d_hm=("d_hm", "mean"), Z0=("Z0", "mean"), Z1=("Z1", "mean"), I=("k_I", "mean"), I_plus=("k_Ip", "mean"), I_minus=("k_Im", "mean"),
                                 I_in=("k_Iin", "mean"), I_out=("k_Iout", "mean"), bulk_a=("k_a", "mean"), bulk_b=("k_b", "mean"), taylor_ratio=("k_taylor_ratio", "mean"),
                                 c_true=("k_c_true", "first"), c_in=("k_cin", "first"), c_out=("k_cout", "first"), M_A=("k_M_A", "median"), M_B=("k_M_B", "median"),
                                 Mstar0=("k_Mstar0", "median"), MstarDM=("k_MstarDM", "median"), rhostar0_B=("k_rhostar0_B", "median"), rhostar0_A=("k_rhostar0_A", "median")).reset_index()
    agg["bias"] = agg["est"] - agg["tau"]; agg["bias_se"] = agg["sd"] / np.sqrt(agg["n_rep"])
    agg["klass"] = np.where(agg["tag"].isin(INSIDE), "inside", "violating")
    agg["B_taylor_at_MA"] = agg["M_A"] * (1 - 2 * agg["design.p"] + 2 * agg["design.p"] ** 2) / 2
    agg["B_star_at_MA"], agg["B_star_at_MB"] = agg["M_A"] * agg["I"], agg["M_B"] * agg["I"]
    agg["B_star_true"] = agg["c_true"] * agg["I"]
    agg["B_taylor_true"] = agg["c_true"] * (1 - 2 * agg["design.p"] + 2 * agg["design.p"] ** 2) / 2
    agg["scale"] = SCALE
    for lab in ("A_sw_two", "B_sw_two", "A_sw_tay"):
        cv = ((df[f"h9_{lab}_lo"] <= df["tau"]) & (df["tau"] <= df[f"h9_{lab}_hi"])).groupby([df[k] for k in cellk2]).agg(["sum", "size"])
        ph = [wilson(k, n) for k, n in zip(cv["sum"], cv["size"])]
        agg[f"cover_{lab}"] = [x[0] for x in ph]; agg[f"cover_{lab}_lo"] = [x[1] for x in ph]; agg[f"cover_{lab}_hi"] = [x[2] for x in ph]
    for r in (1, 4):
        cv = ((df[f"h9r_B_rho{r}_lo"] <= df["tau"]) & (df["tau"] <= df[f"h9r_B_rho{r}_hi"])).groupby([df[k] for k in cellk2]).agg(["sum", "size"])
        ph = [wilson(k, n) for k, n in zip(cv["sum"], cv["size"])]
        agg[f"cover_B_rho{r}"] = [x[0] for x in ph]; agg[f"cover_B_rho{r}_lo"] = [x[1] for x in ph]; agg[f"cover_B_rho{r}_hi"] = [x[2] for x in ph]
    unsent = lambda t: t.assign(**{_k: t[_k].where(t[_k] >= 0) for _k in ("graph.n", "graph.d", "graph.q")})
    agg["cell_id"] = cell_ids(unsent(agg), "e13b")
    unsent(agg).to_csv("results/tidy/h9_cells.csv", index=False)
    kc = [f"k_K{i}" for i in range(51)]
    km = df.groupby(cellk2)[kc].mean().reset_index()
    kl = km.melt(id_vars=cellk2, value_vars=kc, var_name="i", value_name="K_mean"); kl["u"] = kl["i"].str[3:].astype(int) / 50.0
    kl = kl.drop(columns="i").merge(agg[cellk2 + ["cell_id"]], on=cellk2)
    unsent(kl).to_csv("results/tidy/h9_kernel.csv", index=False)
    print("\nwrote results/tidy/h9_cells.csv", len(agg), "and h9_kernel.csv", len(kl))
