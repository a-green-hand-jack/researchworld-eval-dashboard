"""Aggregate the chunked per-repetition cell files into the tidy result tables read by the paper and the figures.

usage: make_results.py [cells_dir] [out_dir]        (defaults: results/cells, results/)
Writes  cells.csv  paired.csv  nstar.csv  gap_estimate.csv  (and reads e2_floor.csv, oracle_quantile.csv written by their own scripts).
Every row is computed from the stored per-repetition intervals of one cell (one (source, n, N); all arms on the same draws).
Column definitions are in results/README.md.
"""
import sys, glob, re, json, collections, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
import numpy as np, pandas as pd
from scipy import stats
from calppi.summarize import wilson, matched_width

cdir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RESULTS, "cells")
odir = sys.argv[2] if len(sys.argv) > 2 else RESULTS
Z95 = 1.959964
ALPHA = 0.05
B = 2000
rng = np.random.default_rng(20261206)

METHOD = {"classical": "classical", "ppi": "ppi", "ppipp": "ppi++", "cross1d": "crossppi_1d", "cal_tuned": "calppi_1d_tuned",
          "calppi": "calppi", "calppi_bin": "calppi_bin", "strat": "strat_ppi", "astar": "A_star"}
CROSSFIT = {"cross1d", "cal_tuned", "calppi", "calppi_bin"}
RUNG = {"classical": 0, "ppi": 1, "ppi++": 2, "calppi_1d_tuned": 3, "calppi": 4}
RULE = {"": "inversion", "_r": "inversion_rearranged", "_rn": "inversion_rearranged_nullvar"}
PRIMARY_Q = (0.25, 0.5, 0.75)
PRIMARY_SETS_Q = ("gene_expression", "census_income", "acs_income", "california_housing")
PRIMARY_SETS_MEAN = PRIMARY_SETS_Q + ("census_healthcare", "census_education", "plankton_noshift", "galaxies", "alphafold")


def parse(arm):
    for suf in ("_rn", "_r"):
        if arm.endswith(suf):
            return arm[: -len(suf)], suf
    return arm, ""


def is_primary_cell(src, n, N):
    if src == "alphafold":
        return (n, N) == (196, 1960)
    if src == "galaxies":
        return (n, N) == (200, 2000)
    if src == "california_housing":
        return (n, N) == (200, 2000)
    return src in PRIMARY_SETS_MEAN and N == 10 * n and n in (200, 1000)


def load_groups():
    groups = collections.defaultdict(list)
    for p in sorted(glob.glob(f"{cdir}/*.npz")):
        m = re.match(r".*/(.+)_n(\d+)_N(\d+)_(\w+)_s(\d+)_r(\d+)\.npz", p)
        groups[(m[1], int(m[2]), int(m[3]), m[4], int(m[5]))].append((int(m[6]), p))
    return groups


def load_cell(lst):
    outs, meta = [], None
    for r0, p in sorted(lst):
        d = np.load(p, allow_pickle=False)
        meta = json.loads(str(d["meta"]))
        outs.append({k: d[k] for k in d.files if k != "meta"})
    out = {k: np.concatenate([o[k] for o in outs], 0) for k in outs[0]}
    meta["reps"] = out["mean_est"].shape[0]
    return out, meta


def interval_score(lo, hi, t):
    return (hi - lo) + (2 / ALPHA) * (np.maximum(lo - t, 0) + np.maximum(t - hi, 0))


def base_row(meta, estimand, q, method, interval, extra=None):
    kind = meta["kind"]
    d = dict(dataset=meta["source"], estimand=estimand, q_or_t=q, n=meta["n"], N=meta["N"], method=method, interval=interval,
             K=5 if method in {METHOD[a] for a in CROSSFIT} else np.nan, n_reps=meta["reps"],
             truth_source={"pool": "pool", "synth": "synthetic", "shift": "shift: mean of Y_unlabeled (2014)"}[kind],
             pool_fraction=meta["frac"] if np.isfinite(meta["frac"]) else np.nan, is_primary=False, status="run")
    if extra:
        d.update(extra)
    return d


def cov_cols(cov, w, isc, R, matched=None):
    lo, hi = wilson(cov.sum(), R)
    p = cov.mean()
    return dict(coverage=p, coverage_mcse=np.sqrt(p * (1 - p) / R), cov_lo=lo, cov_hi=hi, mean_width=w.mean(), width_se=w.std(ddof=1) / np.sqrt(R),
                interval_score=isc.mean(), interval_score_se=isc.std(ddof=1) / np.sqrt(R))


def process_cell(key, lst):
    out, meta = load_cell(lst)
    src, n, N = meta["source"], meta["n"], meta["N"]
    R = meta["reps"]
    arms = meta["arms"]
    cg = np.array(meta["cgrid"])
    i95 = int(np.where(np.isclose(cg, 1.96))[0][0])
    crow, widths = [], {}  # widths[(estimand_label, method, interval)] = per-rep widths (R,)
    prim_cell = is_primary_cell(src, n, N)
    # ---------------- mean
    if key[3] in ("mean", "both"):
        t = meta["truth_mean"]
        est, se = out["mean_est"], out["mean_se"]
        for a, name in enumerate(arms):
            if name.endswith("_r") or name.endswith("_rn") or not np.isfinite(est[:, a]).all():
                continue
            base, _ = parse(name)
            m = METHOD[base]
            lo, hi = est[:, a] - Z95 * se[:, a], est[:, a] + Z95 * se[:, a]
            w = hi - lo
            cov = (lo <= t) & (t <= hi)
            tc = stats.t.ppf(0.975, n - 1)
            cov_t = np.abs(est[:, a] - t) <= tc * se[:, a]
            err = np.abs(est[:, a] - t) / se[:, a]
            # matched coverage: critical value c* with 95% coverage over the draws (oracle-calibrated diagnostic)
            cstar = np.quantile(err, 0.95)
            r = base_row(meta, "mean", np.nan, m, "z", dict(coverage_t=cov_t.mean(), matched_cov_level=0.95, matched_cov_width=2 * cstar * se[:, a].mean(),
                                                           matched_cstar=cstar, truth=t, clip_frac=np.nan, ladder_rung=RUNG.get(m, np.nan)))
            r.update(cov_cols(cov, w, interval_score(lo, hi, t), R))
            r["is_primary"] = prim_cell and src in PRIMARY_SETS_MEAN
            crow.append(r)
            widths[("mean", m, "z")] = w
        for ip, (nm, m) in enumerate([("pkg_ppi", "package_ppi"), ("pkg_ppipp", "package_ppi++")]):
            lo, hi = out["pkg_mean"][:, ip, 0], out["pkg_mean"][:, ip, 1]
            w = hi - lo
            cov = (lo <= t) & (t <= hi)
            r = base_row(meta, "mean", np.nan, m, "z (ppi-python 0.2.3, alpha=0.05)", dict(truth=t, ladder_rung=np.nan))
            r.update(cov_cols(cov, w, interval_score(lo, hi, t), R))
            r["is_primary"] = prim_cell and src in PRIMARY_SETS_MEAN
            crow.append(r)
            widths[("mean", m, "z")] = w
    # ---------------- quantiles
    if key[3] in ("quant", "both") and any(meta["q_valid"]):
        tq = np.array(meta["truth_q"])
        lo_all, hi_all = out["q_lo"].astype(float), out["q_hi"].astype(float)
        for iq, q in enumerate(meta["qs"]):
            if not meta["q_valid"][iq]:
                continue
            covc = (lo_all[:, :, iq] <= tq[iq]) & (tq[iq] <= hi_all[:, :, iq])
            widc = hi_all[:, :, iq] - lo_all[:, :, iq]
            for a, name in enumerate(arms):
                base, suf = parse(name)
                m = METHOD[base]
                lo, hi = lo_all[:, a, iq, i95], hi_all[:, a, iq, i95]
                w = hi - lo
                cov = covc[:, a, i95]
                cstar, wm = matched_width(covc[:, a].mean(0), widc[:, a].mean(0), cg)
                r = base_row(meta, "quantile", q, m, RULE[suf],
                             dict(matched_cov_level=0.95, matched_cov_width=wm, matched_cstar=cstar, truth=tq[iq],
                                  clip_frac=out["q_clip"][:, a, iq].mean(), ladder_rung=np.nan))
                r.update(cov_cols(cov, w, interval_score(lo, hi, tq[iq]), R))
                r["is_primary"] = bool(prim_cell and src in PRIMARY_SETS_Q and any(np.isclose(q, x) for x in PRIMARY_Q) and suf == "_rn")
                crow.append(r)
                assert (f"q{q:.2f}", m, RULE[suf]) not in widths, "quantile level label collision"
                widths[(f"q{q:.2f}", m, RULE[suf])] = w
    return crow, widths, out, meta


# paired contrasts -------------------------------------------------------------------------------------------------
NSTORE = collections.defaultdict(dict)


def paired_rows(meta, widths, prim_cell, store):
    """Ratios of mean widths over the same draws (bootstrap over repetitions) of every method against the reference
    methods; quantile references use the same interval rule as the method (P-i: own PPI++; P-ii: A*), plus the
    packaged-equivalent PPI (lambda=1, plain inversion)."""
    R = meta["reps"]
    C = rng.multinomial(R, np.ones(R) / R, size=B).astype(np.float32)
    rows = []
    keys = list(widths)
    ests = sorted({k[0] for k in keys})
    for est in ests:
        ks = [k for k in keys if k[0] == est]
        W = np.column_stack([widths[k] for k in ks])
        mean_w = W.mean(0)
        boot = (C @ W.astype(np.float32)) / R
        pos = {k: i for i, k in enumerate(ks)}
        for k in ks:
            _, m, rule = k
            refs = []
            if est == "mean":
                refs = [("ppi++", "z"), ("package_ppi++", "z"), ("A_star", "z")]
            else:
                refs = [("ppi++", rule), ("A_star", rule), ("ppi", "inversion")]
            for rm, rr in refs:
                kr = (est, rm, rr)
                if kr not in pos or k == kr:
                    continue
                i, j = pos[k], pos[kr]
                ratio = mean_w[i] / mean_w[j]
                rb = boot[:, i] / boot[:, j]
                d = base_row(meta, "mean" if est == "mean" else "quantile", np.nan if est == "mean" else float(est[1:]), m, rule if est != "mean" else "z")
                pr = ratio_prim = bool(prim_cell and m == "calppi" and rm in ("ppi++", "package_ppi++", "A_star") and
                                       (est == "mean" and meta["source"] in PRIMARY_SETS_MEAN or
                                        est != "mean" and meta["source"] in PRIMARY_SETS_Q and any(np.isclose(float(est[1:]), x) for x in PRIMARY_Q)
                                        and rule == "inversion_rearranged_nullvar"))
                d.update(ref_method=rm, ref_interval=rr, ratio_of_means=ratio, ratio_lo=np.quantile(rb, 0.025), ratio_hi=np.quantile(rb, 0.975),
                         ratio_mean_of_ratios=float(np.nanmean(np.where(W[:, j] > 0, W[:, i] / np.where(W[:, j] > 0, W[:, j], 1), np.nan))), is_primary=pr)
                rows.append(d)
                if m == "calppi" and rm in ("ppi++", "A_star") and (est == "mean" or rule == "inversion_rearranged_nullvar"):
                    NSTORE[(meta["source"], meta["N"], est, rule, rm)][meta["n"]] = (rb, ratio, d["ratio_hi"])
                if pr:
                    store.append((len(rows) - 1, rb))
    return rows


groups = load_groups()
print(len(groups), "cells")
PLANNED = collections.defaultdict(int)  # (source, n, N) -> repetitions planned in cells.txt (chunks summed)
PL = collections.defaultdict(int)
for l in open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cells.txt")):
    s_, n_, N_, r_, w_, sd_, r0_ = l.split()
    PL[(s_, int(n_), int(N_), w_)] += int(r_)
for (s_, n_, N_, w_), r_ in PL.items():
    PLANNED[(s_, n_, N_)] = max(PLANNED[(s_, n_, N_)], r_)
CELLS, PAIRED, PRIMSTORE, E11 = [], [], [], []
SEEN = {}
for key in sorted(groups):
    crow, widths, out, meta = process_cell(key, groups[key])
    CELLS += crow
    base = len(PAIRED)
    st = []
    PAIRED += paired_rows(meta, widths, is_primary_cell(meta["source"], meta["n"], meta["N"]), st)
    PRIMSTORE += [(base + i, rb) for i, rb in st]
    SEEN[(meta["source"], meta["n"], meta["N"])] = meta
    # ---- E11: L-based estimate of the gap vs the realised efficiency (mean)
    if key[3] in ("mean", "both"):
        arms = meta["arms"]
        est, se = out["mean_est"], out["mean_se"]
        ia = arms.index("ppipp")
        for num in ("cal_tuned", "calppi", "astar"):
            ib = arms.index(num)
            gh = se[:, ib] / se[:, ia]  # per-draw plug-in estimate of the width ratio num/PPI++ (uses L and U only)
            sdr = est[:, ib].std(ddof=1) / est[:, ia].std(ddof=1)  # realised (Monte-Carlo) ratio of estimator SDs
            idx = rng.integers(0, len(gh), (500, len(gh)))
            sdb = est[idx, ib].std(1, ddof=1) / est[idx, ia].std(1, ddof=1)
            E11.append(dict(dataset=meta["source"], estimand="mean", n=meta["n"], N=meta["N"], method=METHOD[num], ref_method="ppi++",
                            gap_hat_mean=gh.mean(), gap_hat_sd=gh.std(ddof=1), gap_hat_p05=np.quantile(gh, .05), gap_hat_p95=np.quantile(gh, .95),
                            realised_sd_ratio=sdr, realised_sd_lo=np.quantile(sdb, .025), realised_sd_hi=np.quantile(sdb, .975),
                            realised_width_ratio=se[:, ib].mean() / se[:, ia].mean(), n_reps=len(gh)))
cells = pd.DataFrame(CELLS)
cells["reps_planned"] = [PLANNED.get(k, np.nan) for k in zip(cells.dataset, cells.n, cells.N)]
paired = pd.DataFrame(PAIRED)
# simultaneous (Bonferroni) intervals for the primary family
m_fam = len(PRIMSTORE)
paired["ratio_lo_adj"] = np.nan
paired["ratio_hi_adj"] = np.nan
if m_fam:
    for i, rb in PRIMSTORE:
        paired.loc[i, "ratio_lo_adj"] = np.quantile(rb, ALPHA / 2 / m_fam)
        paired.loc[i, "ratio_hi_adj"] = np.quantile(rb, 1 - ALPHA / 2 / m_fam)
paired["family_size"] = np.where(paired.is_primary, m_fam, np.nan)
paired["status"] = "run"
# planned primary cells that were not run
planned = []
for s in PRIMARY_SETS_MEAN:
    for (n, N) in ([(196, 1960)] if s == "alphafold" else [(200, 2000)] if s in ("galaxies", "california_housing") else [(200, 2000), (1000, 10000)]):
        if (s, n, N) not in SEEN:
            planned.append(dict(dataset=s, n=n, N=N, status="not_run", is_primary=True))
cells.loc[cells.n_reps < cells.reps_planned, "status"] = "partial"  # cell still running: fewer repetitions than planned
cells = pd.concat([cells, pd.DataFrame(planned)], ignore_index=True)
cells.to_csv(f"{odir}/cells.csv", index=False)
paired.to_csv(f"{odir}/paired.csv", index=False)
# crossover n*: smallest n of the grid (fixed dataset, N, estimand, rule) at which CalPPI's paired width ratio CI lies below 1
# and CalPPI's coverage (same cell) is not shown to undercover (Wilson upper bound >= 0.95); bootstrap over repetitions.
rows = []
for (src, N, est, rule, rm), dd in NSTORE.items():
    ns = sorted(dd)
    if len(ns) < 3:
        continue
    q = np.nan if est == "mean" else float(est[1:])
    ok = []
    for n_ in ns:
        sel = cells[(cells.dataset == src) & (cells.N == N) & (cells.n == n_) & (cells.method == "calppi") & (cells.estimand == ("mean" if est == "mean" else "quantile")) &
                    (cells.interval == ("z" if est == "mean" else rule))]
        if est != "mean":
            sel = sel[np.isclose(sel.q_or_t, q)]
        ok.append(bool(len(sel) and sel.cov_hi.iloc[0] >= 0.95))
    below = [dd[n_][2] < 1.0 and ok[i] for i, n_ in enumerate(ns)]
    nstar = next((n_ for n_, b_ in zip(ns, below) if b_), np.nan)
    bs = []
    for b_ in range(B):
        nb = next((n_ for i, n_ in enumerate(ns) if dd[n_][0][b_] < 1.0 and ok[i]), np.inf)
        bs.append(nb)
    bs = np.array(bs, float)
    rows.append(dict(dataset=src, estimand="mean" if est == "mean" else "quantile", q_or_t=q, N=N, interval="z" if est == "mean" else rule, ref_method=rm,
                     n_grid=" ".join(map(str, ns)), ratios=" ".join(f"{dd[n_][1]:.3f}" for n_ in ns), n_star=nstar,
                     n_star_lo=np.quantile(bs, 0.025), n_star_hi=np.quantile(bs, 0.975), frac_boot_no_crossing=float(np.isinf(bs).mean())))
pd.DataFrame(rows).to_csv(f"{odir}/nstar.csv", index=False)
pd.DataFrame(E11).to_csv(f"{odir}/gap_estimate.csv", index=False)
print("cells.csv", len(cells), "paired.csv", len(paired), "primary family size", m_fam, "not run:", len(planned))
