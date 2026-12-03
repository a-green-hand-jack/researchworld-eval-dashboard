"""Check each pre-registered prediction P1-P7 against its stated pass criterion, from the per-cell tables in results/tables.
Writes results/tables/prereg_checks.csv (one row per prediction/criterion) and prints the detail."""
import numpy as np
import pandas as pd

T = "results/tables"
rows = []


def add(p, criterion, value, passed, note=""):
    rows.append(dict(prediction=p, criterion=criterion, value=value, passed=passed, note=note))


# ---- P1: sd = sigma sqrt(L/n) on the correctly specified iid slice
e1 = pd.read_csv(f"{T}/E1_cells.csv")
x = e1[(e1.est == "L") & (e1.mech_name == "lin_s1")].copy()
x["ratio"] = x.sd / np.sqrt(x.Lpop / x.n_)
x["ratio_assign"] = x.sd_assign / np.sqrt(x.Lpop / x.n_)
big = x[x.n_ >= 2000]
add("P1", "max |measured sd / (sigma sqrt(L/n)) - 1| over lin_s1 cells with n>=2000", float((big.ratio - 1).abs().max()),
    bool((big.ratio - 1).abs().max() <= 0.10), f"{len(big)} cells; mean ratio {big.ratio.mean():.3f}")
sl = x[x.tag == "E1n"].sort_values("n_")
slope = np.polyfit(np.log(sl.n_), np.log(sl.sd), 1)[0]
add("P1", "log-log slope of sd in n (E1n, d=20, p=.5), predicted -0.5", float(slope), bool(abs(slope + 0.5) < 0.05))
sd_ = x[x.tag == "E1d"].sort_values("d_")
add("P1", "sd ratio sd(d=80)/sd(d=5) vs sqrt(Lpop80/Lpop5) at p=.5 (sqrt(1+d) rule gives %.2f)" % np.sqrt(81 / 6),
    float(sd_.sd.iloc[-1] / sd_.sd.iloc[1]), bool(abs(sd_.sd.iloc[-1] / sd_.sd.iloc[1] / np.sqrt(sd_.Lpop.iloc[-1] / sd_.Lpop.iloc[1]) - 1) < 0.10),
    f"predicted {np.sqrt(sd_.Lpop.iloc[-1] / sd_.Lpop.iloc[1]):.3f}")

# ---- P2: sigma=0 with curvature / 2-hop: HAC vs measured assignment sd
y = e1[(e1.est == "L") & (e1.mech_name.isin(["hop2_s0", "nl_s0", "hop2_s1", "nl_s1"]))].copy()
for k in ("iid", "hc", "hac"):
    y["r_" + k] = y["se_" + k] / y.sd_assign
y["inflate"] = y.sd_assign / y.se_iid
for mech, s in y.groupby("mech_name"):
    for k in ("iid", "hc", "hac"):
        add("P2", f"mean se_{k}/sd_assign, {mech}", float(s["r_" + k].mean()), None,
            f"range {s['r_'+k].min():.2f}-{s['r_'+k].max():.2f}")
    add("P2", f"sd_assign / se_iid (inflation over the iid formula), {mech}", float(s.inflate.mean()), None,
        f"range {s.inflate.min():.2f}-{s.inflate.max():.2f}")
low = y[y.d_ <= 10]
hi = y[y.d_ >= 40]
add("P2", "|se_hac/sd_assign - 1| <= 25% for d<=10 (all mech)", float((low.r_hac - 1).abs().max()), bool((low.r_hac - 1).abs().max() <= 0.25),
    f"{len(low)} cells")
add("P2", "|se_hac/sd_assign - 1| <= 25% for d>=40 (all mech)", float((hi.r_hac - 1).abs().max()), bool((hi.r_hac - 1).abs().max() <= 0.25),
    f"{len(hi)} cells; mean ratio {hi.r_hac.mean():.2f}")

# ---- P3: measured bias = exact projection bias; independence of n
z = e1[e1.est == "L"].copy()
z["diff"] = z.bias - z.proj_bias
z["se_diff"] = (z.bias_hi - z.bias_lo) / 3.92
inside = (z["diff"].abs() <= 2 * z.se_diff) | (z["diff"].abs() <= 0.01 * z.scale)
add("P3", "|bias - proj bias| within 2 bootstrap-se (or 1% of scale), all E1 cells", float(inside.mean()), bool(inside.mean() >= 0.9),
    f"{int(inside.sum())}/{len(z)}; max |diff|/scale = {(z['diff'].abs()/z.scale).max():.4f}")
nb = z[(z.tag == "E1n") & (z.mech_name == "nl_s0")].sort_values("n_")
add("P3", "bias/scale of REG-L vs n (nl_s0, E1n): max-min", float((nb.bias / nb.scale).max() - (nb.bias / nb.scale).min()),
    bool((nb.bias / nb.scale).max() - (nb.bias / nb.scale).min() < 0.02), "bias/scale = " + ", ".join(f"{v:.3f}" for v in nb.bias / nb.scale))

# ---- P4: crossover REG-L vs HT/Hajek
for g in ("E3", "E3b"):
    c = pd.read_csv(f"{T}/{g}_cells.csv")
    nl = c[(c.kappa > 0) | (c.sigma > 0)]
    add("P4", f"{g}: share of cells where REG-L beats oracle-best design-based (all cells)", float(c.reg_beats_design.mean()), None, f"{len(c)} cells")
    cross = []
    for (p, k, s), s_ in c.groupby(["p", "kappa", "sigma"]):
        s_ = s_.sort_values("d")
        w = s_[~s_.reg_beats_design.astype(bool)]
        cross.append(dict(p=p, kappa=k, sigma=s, d_first_design_wins=(w.d.min() if len(w) else np.nan)))
    cross = pd.DataFrame(cross)
    cross.to_csv(f"{T}/{g}_crossing.csv", index=False)
    add("P4", f"{g}: cells (p,kappa,sigma) in which a design-based estimator wins at some d (of {len(cross)})", int(cross.d_first_design_wins.notna().sum()), None)
c3 = pd.read_csv(f"{T}/E3c_cells.csv")
add("P4", "E3c: share of (d,kappa,n) cells where best design-based clearly beats REG-L (CIs separate)", float(c3.design_clearly_beats_L.mean()), None,
    f"{len(c3)} cells; largest n with REG-L ahead / design ahead see E3c_cells.csv")

# ---- P5: collapse
bc = pd.read_csv(f"{T}/E4_bias_collapse.csv")
vs = pd.read_csv(f"{T}/E4_variance_summary.csv")
r = vs[vs.pred == "L_rms"].iloc[0]
add("P5", "variance: sd of log(L_pred/L_meas) across cells (parameter-free L_rms)", float(r.sd_log_ratio), bool(r.max_abs < 0.25), f"max |log ratio| {r.max_abs:.3f}, {int(r.n_cells)} cells")
for coord in ("log dbar", "log dharm", "log s_rms", "p only"):
    s = bc[(bc.coordinate == coord)]
    for _, q in s.iterrows():
        add("P5", f"bias collapse R2 [{coord}; {q.scheme}]", float(q.R2), bool(q.R2 >= 0.8) if "p=0.5" in q.scheme or coord != "p only" else None, f"n={q.n}")

# ---- P6: GCR U-shape
e6 = pd.read_csv(f"{T}/E6_errors.csv")
for (fam, sg), s in e6[e6.est == "L"].groupby(["fam", "sigma"]):
    s = s.sort_values("radius")
    k = int(s.rmse.values.argmin())
    interior = bool(0 < k < len(s) - 1)
    add("P6", f"GCR REG-L argmin radius [{fam}, sigma={sg}]; registered: interior argmin on sbm/ws, none on er", int(s.radius.values[k]),
        (not interior) if fam == "er" else interior,
        "rmse by radius: " + ", ".join(f"{v:.3f}" for v in s.rmse))

# ---- P7: REG-C / REG-Q lower the bias floor and inflate sd; trees worst at the corner
e9 = pd.read_csv(f"{T}/E9_errors.csv")
for est in ("L", "C", "ML", "GNN", "GCN"):
    s = e9[e9.est == est].sort_values("d_")
    add("P7", f"E9 {est}: bias at d=5,10,20,40", None, None, ", ".join(f"{v:.2f}" for v in s.bias) + " | sd " + ", ".join(f"{v:.2f}" for v in s.sd))
add("P7", "REG-C |bias| < REG-L |bias| at every d in E9", None,
    bool((e9[e9.est == "C"].sort_values("d_").bias.abs().values < e9[e9.est == "L"].sort_values("d_").bias.abs().values).all()), "")
add("P7", "REG-C sd > REG-L sd at every d in E9", None,
    bool((e9[e9.est == "C"].sort_values("d_").sd.values > e9[e9.est == "L"].sort_values("d_").sd.values).all()), "")
add("P7", "ML |bias| largest among {L,C,ML,GNN} at d=40", None,
    bool(e9[(e9.d_ == 40) & e9.est.isin(["L", "C", "ML", "GNN"])].set_index("est").bias.abs().idxmax() == "ML"),
    "largest: " + e9[(e9.d_ == 40) & e9.est.isin(["L", "C", "ML", "GNN"])].set_index("est").bias.abs().idxmax())

out = pd.DataFrame(rows)
out.to_csv(f"{T}/prereg_checks.csv", index=False)
pd.set_option("display.width", 250, "display.max_colwidth", 120, "display.max_rows", 200)
print(out.to_string())
