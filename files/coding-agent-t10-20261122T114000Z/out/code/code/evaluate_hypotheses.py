"""Apply the decision rules registered in DESIGN.md to the summary tables.
Usage: python -I code/evaluate_hypotheses.py results/summary results/hypotheses.json
Prints a verdict per hypothesis with the cells behind it (counts, not tests; no multiplicity correction)."""
import json, sys
import numpy as np
import pandas as pd

S = sys.argv[1]
df = pd.concat([pd.read_csv(f"{S}/summary_real.csv"), pd.read_csv(f"{S}/summary_synth.csv")], ignore_index=True)
pop = json.load(open("/work/results/population.json"))
df["valid_gain"] = (df["q_ppipp_t_hi"] < 0.99) & (df["coverage"] >= 0.94)
key = df.set_index(["setting", "n", "N", "method"])
assert key.index.is_unique
out = {}

RAW = ["pool-galaxies-raw", "pool-forest-raw", "pool-alphafold-raw", "pool-gene_expression-raw", "pool-census_income-raw",
       "pool-census_healthcare-raw", "pool-census_education-raw"]
LOGIT = ["pool-galaxies-logit", "pool-forest-logit", "pool-alphafold-logit", "pool-census_healthcare-logit"]
FLEX = ["sp3_t", "sp5_t", "sp8_t", "bin10_t", "cfiso_t", "select_t"]
N0 = 10000


def sel(setting=None, n=None, methods=None, N=N0):
    d = df[df.N == N]
    if setting is not None:
        d = d[d.setting.isin(setting if isinstance(setting, list) else [setting])]
    if n is not None:
        d = d[d.n.isin(n if isinstance(n, list) else [n])]
    if methods is not None:
        d = d[d.method.isin(methods)]
    return d


# H1
h1 = {}
for n in (500, 1000, 2000):
    d = sel(RAW, n, FLEX)
    h1[n] = {s: sorted(d[(d.setting == s) & d.valid_gain].method.tolist()) for s in RAW}
n2000 = {s: v for s, v in h1[2000].items() if v}
out["H1"] = dict(verdict="supported" if len(n2000) <= 1 else "refuted", settings_with_valid_gain_n2000=n2000, by_n=h1,
                 min_q=float(sel(RAW, 2000, FLEX).q_ppipp_t.min()))
# H2
rows = []
for s in ["nonlin-0", "nonlin-0.25", "nonlin-0.5", "nonlin-1", "nonlin-2"]:
    for n in (1000, 2000):
        for m in ("sp5_t", "sp8_t"):
            r = sel(s, n, [m]).iloc[0]
            rows.append((s, n, m, r.q_ppipp_t, r.q_pred, r.q_ppipp_t - r.q_pred))
a = pd.DataFrame(rows, columns=["setting", "n", "method", "q_obs", "q_pred", "diff"])
rows = []
for N in (100, 300, 1000, 10000, 100000):
    for m in ("sp5_t", "sp8_t"):
        r = df[(df.setting == "nonlin-1") & (df.n == 300) & (df.N == N) & (df.method == m)].iloc[0]
        rows.append((N, m, r.q_ppipp_t, r.q_pred, r.q_ppipp_t - r.q_pred))
b = pd.DataFrame(rows, columns=["N", "method", "q_obs", "q_pred", "diff"])
out["H2"] = dict(verdict="supported" if (a["diff"].abs().max() <= 0.02 and b["diff"].abs().max() <= 0.03) else "refuted",
                 max_abs_diff_gamma_grid=float(a["diff"].abs().max()), max_abs_diff_Nsweep=float(b["diff"].abs().max()),
                 gamma_grid=a.round(4).to_dict("records"), N_sweep=b.round(4).to_dict("records"))
# H3
cells = {}
for s in LOGIT + ["nonlin-0.5", "nonlin-1", "nonlin-2"]:
    d = sel(s, 2000, ["sp5_t", "select_t"])
    cells[s] = dict(valid_gain_any=bool(d.valid_gain.any()), q=d.set_index("method").q_ppipp_t.round(4).to_dict(),
                    q_pred_sp5=float(d[d.method == "sp5_t"].q_pred.iloc[0]))
out["H3"] = dict(verdict="supported" if all(v["valid_gain_any"] for v in cells.values()) else "refuted", cells=cells)
# H4
d = sel(RAW + ["nonlin-0"], [30, 50], ["sp5_t", "sp8_t", "bin10_t", "select_t", "cfiso_t"])
out["H4"] = dict(verdict="supported" if not d.valid_gain.any() else "refuted", n_cells=int(len(d)), n_valid_gain=int(d.valid_gain.sum()),
                 gains=d[d.valid_gain][["setting", "n", "method", "q_ppipp_t", "q_ppipp_t_hi", "coverage"]].round(4).to_dict("records"),
                 q_range=[float(d.q_ppipp_t.min()), float(d.q_ppipp_t.max())])
# H5
e = []
for (a_, b_) in [(0, 0), (0.5, 0), (1, 0), (0, 0.7), (0.5, 0.7)]:
    s = f"extra-{a_}-{b_}"
    for m, pk in (("linX_t", "linX"), ("sp3X_t", "sp3X"), ("cfgbm_t", "gbmX_heldout")):
        exc = pop[s][pk] - pop[s]["rho2"]
        r = sel(s, 1000, [m]).iloc[0]
        exp_gain = exc >= 0.05
        exp_none = exc < 0.005
        ok = (r.valid_gain if exp_gain else (not r.valid_gain if exp_none else None))
        e.append(dict(setting=s, method=m, pop_excess=round(exc, 4), q=round(r.q_ppipp_t, 4), q_hi=round(r.q_ppipp_t_hi, 4), cov=round(r.coverage, 4),
                      valid_gain=bool(r.valid_gain), q_pred=round(r.q_pred, 4), rule_ok=None if ok is None else bool(ok)))
cen = sel(["pool-census_income-raw", "pool-census_healthcare-raw", "pool-census_education-raw"], None, ["linX_t", "sp3X_t", "cfgbm_t"])
rule_ok = all(x["rule_ok"] in (True, None) for x in e) and not cen.valid_gain.any()
out["H5"] = dict(verdict="supported" if rule_ok else "refuted", extra=e, census_valid_gains=int(cen.valid_gain.sum()), census_cells=int(len(cen)),
                 census_q_range=[float(cen.q_ppipp_t.min()), float(cen.q_ppipp_t.max())],
                 census_q_best=cen.sort_values("q_ppipp_t").head(3)[["setting", "n", "method", "q_ppipp_t", "q_ppipp_t_lo", "q_ppipp_t_hi", "coverage"]].round(4).to_dict("records"))
# H6
bp = sel(["binpred", "plankton-noshift"], None, ["sp3_t", "sp5_t", "sp8_t", "bin10_t"])
bp = bp[(bp.setting == "binpred") | (bp.N == N0)]
c6 = sel(["binpred", "plankton-noshift"], None, ["cfiso_t", "select_t"])
c6 = c6[c6.n >= 500]
out["H6"] = dict(verdict="supported" if (abs(bp.q_ppipp_t - 1).max() <= 0.005 and abs(c6.q_ppipp_t - 1).max() <= 0.02) else "refuted",
                 max_abs_dev_basis=float(abs(bp.q_ppipp_t - 1).max()), max_abs_dev_cfiso_select=float(abs(c6.q_ppipp_t - 1).max()))
# H7
p = sel("plankton-shift", 2000)
c = p.set_index("method").coverage
h7a = (c["ppi_z"] >= 0.94) and (c["ppipp_t"] < 0.94)
cs = sel("covshift-0.5-1", 2000).set_index("method").coverage
h7b = (cs["sp3_lam1"] >= 0.94) and (cs["ppipp_t"] < 0.94)
out["H7"] = dict(verdict="supported" if (h7a and h7b) else "refuted", plankton_shift_n2000_cov=c.round(4).to_dict(),
                 covshift_0p5_1_n2000_cov=cs.round(4).to_dict(), plankton_ok=bool(h7a), covshift_ok=bool(h7b),
                 classical_cov_plankton_shift={int(n): float(sel("plankton-shift", n, ["classical_t"]).coverage.iloc[0]) for n in (100, 500, 2000)})
# H8
bins = RAW[:3] + ["pool-census_healthcare-raw"] + LOGIT + ["binpred"]
bins = [s for s in bins if s in set(df.setting)]
bins = list(dict.fromkeys(bins))
w = []
for s in bins:
    for n in (30, 50):
        dd = sel(s, n, ["wilson_ppipp", "ppipp_z"]).set_index("method")
        w.append(dict(setting=s, n=n, cov_wilson=dd.loc["wilson_ppipp", "coverage"], cov_z=dd.loc["ppipp_z", "coverage"],
                      closer=bool(abs(dd.loc["wilson_ppipp", "coverage"] - .95) < abs(dd.loc["ppipp_z", "coverage"] - .95)),
                      width_ratio=dd.loc["wilson_ppipp", "width"] / dd.loc["ppipp_z", "width"]))
w = pd.DataFrame(w)
out["H8"] = dict(verdict="supported" if w.closer.sum() > len(w) / 2 else "refuted", n_cells=int(len(w)), n_closer=int(w.closer.sum()),
                 mean_cov_wilson=float(w.cov_wilson.mean()), mean_cov_z=float(w.cov_z.mean()), mean_width_ratio=float(w.width_ratio.mean()))
# H9 descriptive: share of cells with significant undercoverage, by method
sig = df.assign(sig_under=df.cov_hi < 0.95)
iid = sig[~sig.setting.isin(["plankton-shift"]) & ~sig.setting.str.startswith("covshift")]
out["H9"] = dict(verdict="descriptive", share_sig_undercoverage_by_method=iid.groupby("method").sig_under.mean().round(3).to_dict(),
                 share_cov_below_094_by_method=iid.assign(b=iid.coverage < 0.94).groupby("method").b.mean().round(3).to_dict(),
                 n_cells_by_method=iid.groupby("method").size().to_dict())
json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
for k, v in out.items():
    print(k, v["verdict"])
