"""Derived tables for the paper from results/perrep/*.npz, results/oracle_quantile.csv, results/summary_*.csv.
Writes results/tables/*.csv.  All ratios are ratios of mean widths over paired repetitions (same draws), bootstrap 95% CI over repetitions."""
import sys, glob, json, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from calppi.paths import RESULTS
import numpy as np, pandas as pd
from calppi.summarize import wilson

R = RESULTS; os.makedirs(f"{R}/tables", exist_ok=True)
rng = np.random.default_rng(2024)
Z95 = 1.959964
KEY = {}
for p in glob.glob(f"{R}/perrep/*.npz"):
    m = re.match(r".*/(.+)_n(\d+)_N(\d+)_(\w+)\.npz", p); KEY[(m[1], int(m[2]), int(m[3]), m[4])] = p
_cache = {}
def get(src, n, N, what="both"):
    k = (src, n, N, what)
    if k not in _cache:
        d = np.load(KEY[k]); _cache[k] = ({a: d[a] for a in d.files if a != "meta"}, json.loads(str(d["meta"])))
    return _cache[k]

def bratio(wa, wb, B=2000):
    ok = np.isfinite(wa) & np.isfinite(wb); wa, wb = wa[ok], wb[ok]; r = len(wa)
    i = rng.integers(0, r, (B, r)); rat = wa[i].mean(1) / wb[i].mean(1)
    return wa.mean() / wb.mean(), np.quantile(rat, .025), np.quantile(rat, .975)

def qratio(src, n, N, a, b, what="both"):
    d, m = get(src, n, N, what); ia, ib = m["arms"].index(a), m["arms"].index(b); rows = []
    for iq, q in enumerate(m["qs"]):
        if not m["q_valid"][iq]: continue
        r, lo, hi = bratio(d["width95"][:, ia, iq].astype(float), d["width95"][:, ib, iq].astype(float))
        rows.append(dict(source=src, n=n, N=N, q=q, num=a, den=b, ratio=r, lo=lo, hi=hi))
    return rows

def mratio(src, n, N, a, b, what="both"):
    d, m = get(src, n, N, what); ia, ib = m["arms"].index(a), m["arms"].index(b)
    r, lo, hi = bratio(d["mean_se"][:, ia], d["mean_se"][:, ib])
    return dict(source=src, n=n, N=N, num=a, den=b, ratio=r, lo=lo, hi=hi)

orc = pd.read_csv(f"{R}/oracle_quantile.csv")
def oracle_ratio(src, q, n, N, kind):
    o = orc[(orc.source == src) & np.isclose(orc.q, q)].iloc[0]; kap = N / (n + N)
    vppipp = o.Vpsi * (1 - kap * o.r2_t); vfloor = o.Vpsi * (1 - kap * o.eta2_t)
    vppi = (o.Vpsi - 2 * o.covpb + o.Vb) / n + o.Vb / N
    return {"floor/ppipp": np.sqrt(vfloor / vppipp), "floor/ppi": np.sqrt(vfloor / n / vppi), "ppipp/ppi": np.sqrt(vppipp / n / vppi)}[kind]

cells = sorted(KEY)
srcs_q = [s for s in ("gene_expression", "census_income", "acs_income", "california_housing", "synth_lin", "synth_lin_het", "synth_tanh", "synth_sq", "synth_step_t5", "synth_lin_het2") if any(k[0] == s for k in cells)]
NMAIN = {"gene_expression": 5000, "census_income": 10000, "acs_income": 10000, "california_housing": 2000}
for s in srcs_q:
    NMAIN.setdefault(s, 5000)

# ---- A/B: quantile width ratios on the n grid (main N)
rows = []
for s in srcs_q:
    for k in cells:
        if k[0] == s and k[2] == NMAIN[s] and k[3] == "both":
            for a, b in (("calppi_r", "ppipp_r"), ("calppi_r", "ppi"), ("ppipp_r", "ppi"), ("calppi", "ppipp"), ("strat", "ppipp_r"), ("calppi_bin_r", "ppipp_r"), ("calppi_r", "classical")):
                rows += qratio(s, k[1], k[2], a, b)
qr = pd.DataFrame(rows)
qr["oracle_floor_over_ppipp"] = [oracle_ratio(r.source, r.q, r.n, r.N, "floor/ppipp") if r.num == "calppi_r" and r.den == "ppipp_r" else np.nan for r in qr.itertuples()]
qr["oracle_floor_over_ppi"] = [oracle_ratio(r.source, r.q, r.n, r.N, "floor/ppi") if r.num == "calppi_r" and r.den == "ppi" else np.nan for r in qr.itertuples()]
qr.to_csv(f"{R}/tables/quantile_width_ratios.csv", index=False)

# ---- crossover n*: smallest n in the grid with upper CI < 1 for calppi_r/ppipp_r, and whether it stays below for larger n
x = qr[(qr.num == "calppi_r") & (qr.den == "ppipp_r")]
rows = []
for (s, q), g in x.groupby(["source", "q"]):
    g = g.sort_values("n"); below = g[g.hi < 1.0]
    rows.append(dict(source=s, q=q, n_grid=list(g.n), ratios=list(g.ratio.round(3)), first_n_ci_below_1=int(below.n.min()) if len(below) else np.nan,
                     ratio_at_min_n=g.ratio.iloc[0], ratio_at_max_n=g.ratio.iloc[-1], min_n=int(g.n.min())))
pd.DataFrame(rows).to_csv(f"{R}/tables/crossover_n.csv", index=False)

# ---- mean ratios (E2 simulated, all sets with mean cells)
rows = []
for k in cells:
    if k[3] in ("both", "mean"):
        src, n, N, what = k
        if src.startswith("synthq") or (what == "both" and N != NMAIN.get(src, N) and src not in ("synth_tanh", "synth_lin_het")): pass
        for a, b in (("calppi", "ppipp"), ("ppipp", "ppi"), ("ppipp", "classical"), ("strat", "ppipp"), ("cal_tuned", "ppipp"), ("calppi_bin", "ppipp")):
            rows.append(mratio(src, n, N, a, b, what))
mr = pd.DataFrame(rows)
e2 = pd.read_csv(f"{R}/e2_floor.csv").set_index("dataset")
def mean_oracle(r):
    if r.num != "calppi" or r.den != "ppipp": return np.nan
    kap = r.N / (r.n + r.N)
    if r.source in e2.index:
        o = e2.loc[r.source]; return np.sqrt((1 - kap * o.eta2_best) / (1 - kap * o.r2))
    if r.source.startswith("synth"):
        from calppi.pools import get_source
        o = get_source(r.source).moments(None); return np.sqrt((1 - kap * o["eta2"]) / (1 - kap * o["r2"]))
    return np.nan
mr["oracle_floor_over_ppipp"] = [mean_oracle(r) for r in mr.itertuples()]
mr.to_csv(f"{R}/tables/mean_width_ratios.csv", index=False)

# ---- coverage table: per arm and n, over (source, q) cells
rows = []
for k in cells:
    src, n, N, what = k
    d, m = get(*k)
    if "cover95" in d:
        for ia, a in enumerate(m["arms"]):
            for iq, q in enumerate(m["qs"]):
                if not m["q_valid"][iq]: continue
                c = d["cover95"][:, ia, iq]; lo, hi = wilson(c.sum(), len(c))
                rows.append(dict(source=src, n=n, N=N, estimand=f"q{q:.1f}", arm=a, cover=c.mean(), lo=lo, hi=hi, reps=len(c), clip=d["clip95"][:, ia, iq].mean()))
    if what in ("both", "mean"):
        t = m["truth_mean"]
        for ia, a in enumerate(m["arms"]):
            if a.endswith("_r") or a.endswith("_rn") or not np.isfinite(d["mean_est"][:, ia]).all(): continue
            c = np.abs(d["mean_est"][:, ia] - t) <= Z95 * d["mean_se"][:, ia]; lo, hi = wilson(c.sum(), len(c))
            rows.append(dict(source=src, n=n, N=N, estimand="mean", arm=a, cover=c.mean(), lo=lo, hi=hi, reps=len(c), clip=0.0))
cv = pd.DataFrame(rows); cv.to_csv(f"{R}/tables/coverage_all.csv", index=False)
print("tables written:", len(qr), len(mr), len(cv))
