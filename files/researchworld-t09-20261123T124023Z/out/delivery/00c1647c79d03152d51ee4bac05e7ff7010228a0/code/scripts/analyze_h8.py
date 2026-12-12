"""H8 / C3: step location theta against the relaxed-exposure width delta (grid e12; PREREG.md addendum 2, A).
Reads results/raw/e12.parquet (or the partial cell cache with --partial) and writes results/summary/
  h8_delta_grid.csv  one row per cell x delta: bias, sd, RMSE, undefined share, expected-unbiased flag from the theta-vs-(1-delta) geometry
  h8_cells.csv       one row per cell: RMSE of every estimator incl. Hajek(Lepski), Hajek(plug-in MSE), oracle delta, design-only delta
  h8_pairs.csv       paired win/tie/loss of REG-L against every competitor (paired bootstrap of the RMSE difference, B=400)
  h8_geometry.csv    the two 2x2 geometry tables (prediction i: Hajek unbiased; prediction ii: REG-L loses inside the exposure bulk)."""
import argparse
import sys

import numpy as np
import pandas as pd
from scipy.stats import binom

sys.path.insert(0, ".")
from netgate.hajek import DELTAS  # noqa: E402

ap = argparse.ArgumentParser(); ap.add_argument("--partial", action="store_true"); a = ap.parse_args()
if a.partial:
    from netgate.summ import load_partial
    df = load_partial("e12", "/hutian/work")
else:
    df = pd.read_parquet("results/raw/e12.parquet")
W = 0.18                                  # half 10-90% width of the steepness-12 logistic
SCALE = 2.0                               # |beta| + |gamma|
rng = np.random.default_rng(0)
B = 400
cellk = ["graph.kind", "graph.d", "design.p", "tag"]
name = {dl: f"HJ-{dl:g}" for dl in DELTAS}


def declared_design_delta(d, p, n=2000, m=50):
    for dl in DELTAS[:-1]:
        k1 = np.ceil((1 - dl) * d - 1e-9); k0 = np.floor(dl * d + 1e-9)
        q = min(p * binom.sf(k1 - 1, d, p), (1 - p) * binom.cdf(k0, d, p))
        if n * q >= m:
            return dl
    return 1.0


grid_rows, cell_rows, pair_rows = [], [], []
for key, g in df.groupby(cellk):
    kind, d, p, tag = key
    theta = float(g["out.theta"].iloc[0]) if tag.startswith("theta") else np.nan
    tau = g["tau"].to_numpy()
    err = {nm: g[nm].to_numpy() - tau for nm in ["REG-L", "REG-Q", "REG-O", "DM"]}
    for dl in DELTAS:
        err[name[dl]] = g[name[dl]].to_numpy() - tau
    err["HJ-lepski"] = g["HJ-lepski"].to_numpy() - tau
    err["HJ-mse"] = g["HJ-mse"].to_numpy() - tau
    dd = declared_design_delta(d, p) if kind == "er" else np.nan
    if not np.isnan(dd):
        err["HJ-design"] = err[name[dd]]
    stats = {}
    for nm, e in err.items():
        ok = ~np.isnan(e)
        stats[nm] = dict(bias=float(np.mean(e[ok])) if ok.any() else np.nan, sd=float(np.std(e[ok], ddof=1)) if ok.sum() > 1 else np.nan,
                         rmse=float(np.sqrt(np.mean(e[ok] ** 2))) if ok.any() else np.nan, undef=float(1 - ok.mean()))
    ok_d = [dl for dl in DELTAS if stats[name[dl]]["undef"] <= 0.05]
    dl_orc = min(ok_d, key=lambda dl: stats[name[dl]]["rmse"])
    err["HJ-oracle"] = err[name[dl_orc]]
    stats["HJ-oracle"] = stats[name[dl_orc]]
    dhm = float(g["d_hm"].mean())
    bulk = abs(theta - p) <= 2 * np.sqrt(p * (1 - p) / dhm) if not np.isnan(theta) else np.nan
    for dl in DELTAS:
        s = stats[name[dl]]
        unb_pred = (theta + W <= 1 - dl) and (theta - W >= dl) if not np.isnan(theta) else np.nan
        grid_rows.append(dict(graph=kind, d=d, p=p, tag=tag, theta=theta, delta=dl, bias=s["bias"], sd=s["sd"], rmse=s["rmse"], undefined=s["undef"],
                              n1=float(g[f"HJn1-{dl:g}"].mean()), n0=float(g[f"HJn0-{dl:g}"].mean()), pred_unbiased=unb_pred,
                              meas_unbiased=bool(abs(s["bias"]) <= 0.1 * SCALE) if not np.isnan(s["bias"]) else np.nan))
    row = dict(graph=kind, d=d, p=p, tag=tag, theta=theta, d_hm=dhm, bulk=bulk, delta_oracle=dl_orc, delta_design=dd,
               delta_lepski_median=float(g["HJ-lepski_delta"].median()), delta_mse_median=float(g["HJ-mse_delta"].median()),
               bias_L_pred=float(g["REG-L_biaspred"].mean()), n_rep=len(g))
    for nm, s in stats.items():
        row[f"rmse_{nm}"], row[f"bias_{nm}"], row[f"sd_{nm}"] = s["rmse"], s["bias"], s["sd"]
    cell_rows.append(row)
    names = [n for n in err if n != "REG-L"]
    eL = err["REG-L"] ** 2
    for nm in names:
        e2 = err[nm] ** 2
        ok = ~np.isnan(e2) & ~np.isnan(eL)
        if ok.sum() < 10:
            continue
        idx = rng.integers(0, ok.sum(), (B, ok.sum()))
        a_, b_ = eL[ok], e2[ok]
        diff = np.sqrt(a_[idx].mean(1)) - np.sqrt(b_[idx].mean(1))
        lo, hi = np.quantile(diff, [0.025, 0.975])
        pair_rows.append(dict(graph=kind, d=d, p=p, tag=tag, theta=theta, competitor=nm, rmse_L=float(np.sqrt(a_.mean())), rmse_comp=float(np.sqrt(b_.mean())),
                              diff_lo=lo, diff_hi=hi, outcome="win" if hi < 0 else ("loss" if lo > 0 else "tie"), n_pairs=int(ok.sum())))
grid = pd.DataFrame(grid_rows); cells = pd.DataFrame(cell_rows); pairs = pd.DataFrame(pair_rows)
grid.to_csv("results/summary/h8_delta_grid.csv", index=False)
cells.to_csv("results/summary/h8_cells.csv", index=False)
pairs.to_csv("results/summary/h8_pairs.csv", index=False)
pd.set_option("display.width", 220); pd.set_option("display.max_columns", 40)
print(pairs.groupby(["competitor", "outcome"]).size().unstack(fill_value=0))

geo = []
# (i) Hajek unbiased at (theta, delta) vs the geometry prediction, defined cells only (theta cells, delta with <=5% undefined)
gg = grid[grid["theta"].notna() & (grid["undefined"] <= 0.05)]
t1 = pd.crosstab(gg["pred_unbiased"], gg["meas_unbiased"])
print("\n(i) predicted unbiased (rows) vs measured |bias| <= 0.1*scale (cols), all theta-cells x delta:\n", t1)
for r_ in t1.index:
    for c_ in t1.columns:
        geo.append(dict(table="i_hajek_unbiased", predicted=bool(r_), measured=bool(c_), n=int(t1.loc[r_, c_])))
# (ii) REG-L loses to the oracle Hajek inside the bulk
po = pairs[(pairs["competitor"] == "HJ-oracle") & pairs["theta"].notna()].merge(cells[["graph", "d", "p", "tag", "bulk"]], on=["graph", "d", "p", "tag"])
po["loss"] = po["outcome"] == "loss"; po["win"] = po["outcome"] == "win"
t2 = pd.crosstab(po["bulk"].astype(bool), po["outcome"])
print("\n(ii) bulk (rows) vs REG-L outcome against the oracle-delta Hajek:\n", t2)
for r_ in t2.index:
    for c_ in t2.columns:
        geo.append(dict(table="ii_regL_vs_oracle_by_bulk", predicted=bool(r_), measured=c_, n=int(t2.loc[r_, c_])))
for cmp_ in ["HJ-lepski", "HJ-mse", "HJ-design", "DM"]:
    pc = pairs[(pairs["competitor"] == cmp_) & pairs["theta"].notna()].merge(cells[["graph", "d", "p", "tag", "bulk"]], on=["graph", "d", "p", "tag"])
    if len(pc):
        t = pd.crosstab(pc["bulk"].astype(bool), pc["outcome"]); print(f"\n(ii) vs {cmp_}:\n", t)
        for r_ in t.index:
            for c_ in t.columns:
                geo.append(dict(table=f"ii_regL_vs_{cmp_}_by_bulk", predicted=bool(r_), measured=c_, n=int(t.loc[r_, c_])))
pd.DataFrame(geo).to_csv("results/summary/h8_geometry.csv", index=False)
print("\nrelative RMSE to REG-L (median over cells), theta cells:")
th = cells[cells["theta"].notna()]
for nm in ["DM", "HJ-oracle", "HJ-lepski", "HJ-mse", "HJ-design", "REG-Q", "REG-O"]:
    c = f"rmse_{nm}"
    if c in th:
        print(f"  {nm:10s} {np.nanmedian(th[c] / th['rmse_REG-L']):.3f}")

# ---- tidy file for the figures: one row per (cell, competitor), theta and the delta of the competitor ----
cm = cells[["graph", "d", "p", "tag", "d_hm", "bulk", "delta_oracle", "delta_design", "delta_lepski_median", "delta_mse_median"]]
tp = pairs.merge(cm, on=["graph", "d", "p", "tag"])
def _delta(r):
    c = r["competitor"]
    if c.startswith("HJ-") and c[3:].replace(".", "").isdigit():
        return float(c[3:]), "fixed"
    return {"HJ-oracle": (r["delta_oracle"], "oracle"), "HJ-design": (r["delta_design"], "declared-design"),
            "HJ-lepski": (r["delta_lepski_median"], "declared-lepski"), "HJ-mse": (r["delta_mse_median"], "declared-plugin")}.get(c, (np.nan, "none"))
dd_ = tp.apply(_delta, axis=1, result_type="expand"); tp["delta"], tp["delta_kind"] = dd_[0], dd_[1]
tp["one_minus_delta"] = 1 - tp["delta"]
tp["cell_id"] = tp["graph"].astype(str) + "|d" + tp["d"].astype(str) + "|p" + tp["p"].astype(str) + "|" + tp["tag"].astype(str)
tp.rename(columns={"diff_lo": "rmse_diff_lo", "diff_hi": "rmse_diff_hi"}, inplace=True)
tp["rmse_diff"] = tp["rmse_L"] - tp["rmse_comp"]          # REG-L minus competitor; outcome win = REG-L better (CI below 0)
tp.to_csv("results/tidy/c3_theta_delta_pairs.csv", index=False)
print("wrote results/tidy/c3_theta_delta_pairs.csv", len(tp))
