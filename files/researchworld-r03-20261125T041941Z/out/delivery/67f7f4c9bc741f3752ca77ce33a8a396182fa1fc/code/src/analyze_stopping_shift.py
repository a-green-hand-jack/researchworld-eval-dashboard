"""E6b: stopping rules that survive a temporal shift (design selector Aout; imputers fa and ens).

Setting. For a test block the evaluator picks the smallest k at which a calibrated bound on the per-row mean squared z-error of the unrevealed
benchmarks, r_k(i) = sse/nt, is <= tau2 (tau2 = 0.5^2 ... : the tolerances of analyze_stopping.py, plus the RMSE_z grid 0.3, 0.4, 0.5, 0.6).
Coverage = share of the test rows with r_{k_hat}(i) <= tau2 (nominal 1 - alpha, alpha = 0.2 unless stated); early stop = a k <= kmax exists.

Test blocks (the cut is a quantile of the dense dates, as in protocol.make_splits):
  B1 = the headline temporal split (test = dense rows after the 75% cut; history before it);
  B2 = the pseudo-temporal block just before it (window run (0.50, 0.75], history before the 50% cut): a second, earlier evaluation of the
       same procedures (rolling origin), so that the temporal verdict does not rest on one cut.
  B3 = a third, earlier block (window run (0.25, 0.50], history before the 25% cut), calibrated by the window run (0.10, 0.25] (history before the 10% cut):
       the window-calibrated rules were designed after plain/recent/recency/covariate-shift rules failed on B1 and B2 of the MTEB boards; B3 was not used in
       that design (experiment-repo#11).  Present where results/raw/<board>__window__z_w10 exists (win_W only: there is no older window for W1).
Calibration pools (all residuals are out-of-sample for their own fits; only rows dated before the block's cut are ever used):
  L  = leave-family-out rows of the LOFO run dated before the cut (fits use other families, but ALSO later models: no loading drift);
  W  = rows of the window run ending at the cut (fits use history before the window: the residuals include the drift),
       W1 = the window (0.25, 0.50] when the block is B1 (older, weight 1/2), none for B2.
Rules (finite-sample weighted conformal: the (1-alpha) weighted quantile with the test point as mass at +inf):
  plain_L      exchangeable conformal on L (what the main text calls conformal)
  recent_L     L restricted to its most recent 25% (>= 20 rows)
  recw_L       L with exponential recency weights, half-life 25% of the pool (Barber et al. 2023, nonexchangeable CP; sensitivity: half-life 10%, 50%)
  tib_L        L with covariate-shift weights (Tibshirani et al. 2019) from a logistic classifier on (date, mean revealed z) at that k
  win_W        W only (pseudo-temporal residuals of the block before the cut)
  win_WW1      W with W1 at weight 1/2 (older block)
  rho_L / rho_W  model-based variance rescaled by rho_k = realised/predicted from L / W (fa only; a mean-level rule: no coverage guarantee)
  nc_L / nc_W    normalised conformal on r/pvm from L / W (fa only)
  model        raw factor-model predictive variance (fa only)
CI: double family-cluster bootstrap (B resamples): test families resampled for the coverage, pool families resampled for the threshold, so the
uncertainty of the calibration is included.  Output: results/tables/stopping_shift.csv, stopping_shift_summary.csv.
python3 src/analyze_stopping_shift.py [--alpha 0.2] [--B 400]
"""
import argparse, glob, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import boards

TAU2 = [0.5, 0.4, 0.36, 0.3, 0.25, 0.2, 0.16, 0.15, 0.1, 0.09, 0.075]
BOARDS = {"mteb_eng": lambda: boards.mteb_board("eng"), "mteb_wide": lambda: boards.mteb_board("wide"),
          "olb_mmlu57": lambda: boards.olb_board("mmlu57"), "olb_head6": lambda: boards.olb_board("head6"),
          "olb_all62": lambda: boards.olb_board("all62"), "olb2_head6": boards.olb2_board, "helm_lite": boards.helm_board,
          "olb2_sub": boards.olb2_sub_board, "bcb_complete": lambda: boards.bcb_board("complete"), "bcb_instruct": lambda: boards.bcb_board("instruct")}
RAW = "results/raw"


def read_block(path, imp):
    """Aout rows of one run: ids, families, r (n x K), pvm (n x K, fa only), masks (n x K x N), z-truth (n x N), ks"""
    d = pd.read_parquet(path, filters=[("sel", "==", "Aout"), ("imp", "==", imp)])
    d = d[d.draw == 0]
    d = d.assign(r=d.sse / d.nt, pvm=d.pv / d.nt)
    ks = sorted(d.k.unique())
    rows = np.array(sorted(d.row.unique()))
    R = d.pivot(index="row", columns="k", values="r").loc[rows, ks].values
    PV = d.pivot(index="row", columns="k", values="pvm").loc[rows, ks].values
    fam = np.asarray(d.drop_duplicates("row").set_index("row").loc[rows, "fam"].values, dtype=object)
    z = np.load(path.replace(".records.parquet", ".preds.npz"), allow_pickle=True)
    pr = z["rows"]
    pos = {int(x): i for i, x in enumerate(pr)}
    ii = np.array([pos[int(x)] for x in rows])
    M = np.stack([z[f"Aout|S|{k}"][ii] for k in ks], axis=1)
    return dict(rows=rows, fam=fam, R=R, PV=PV, M=M, truth=z["truth"][ii], ks=ks)


def wquantile_stop(vals, w, alpha, wtest):
    """finite-sample weighted conformal threshold: smallest v with sum_{vals<=v} w >= (1-alpha)(sum w + wtest); +inf if none."""
    o = np.argsort(vals)
    cw = np.cumsum(w[o])
    need = (1 - alpha) * (w.sum() + wtest)
    j = np.searchsorted(cw, need - 1e-12)
    return vals[o][j] if j < len(vals) else np.inf


def logit_weights(xc, xt):
    """density ratio p_test(x)/p_cal(x) by a regularised logistic classifier (Newton), x standardised on the pooled rows"""
    X = np.vstack([xc, xt])
    mu, sd = X.mean(0), X.std(0) + 1e-9
    Xs = np.hstack([(X - mu) / sd, np.ones((len(X), 1))])
    y = np.r_[np.zeros(len(xc)), np.ones(len(xt))]
    b = np.zeros(Xs.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-Xs @ b))
        g = Xs.T @ (p - y) + 1.0 * np.r_[b[:-1], 0]
        H = (Xs * (p * (1 - p))[:, None]).T @ Xs + 1.0 * np.diag(np.r_[np.ones(len(b) - 1), 0]) + 1e-6 * np.eye(len(b))
        b = b - np.linalg.solve(H, g)
    p = 1 / (1 + np.exp(-Xs[: len(xc)] @ b))
    w = p / (1 - p) * len(xc) / len(xt)
    return np.clip(w, 0, 20 * max(np.median(w), 1e-3))


class Pool:
    """a calibration pool: residual matrix and per-row metadata; weights are produced per rule"""
    def __init__(self, blk, dates, zmean, zsd):
        self.blk, self.dates = blk, dates
        self.n = len(blk["rows"])
        ks = blk["ks"]
        zt = (blk["truth"] - zmean) / zsd
        self.msz = np.stack([(zt * blk["M"][:, j]).sum(1) / np.maximum(blk["M"][:, j].sum(1), 1) for j in range(len(ks))], axis=1)

    def recency_order(self):
        """age rank in [0, 1): 0 = most recent"""
        o = np.argsort(-self.dates.astype("int64"), kind="stable")
        age = np.empty(self.n)
        age[o] = np.arange(self.n) / max(self.n, 1)
        return age


def thresholds(rule, pools, test, alpha, mult, J, half=0.25, nmin=20):
    """per-k calibration thresholds (length K) for one rule given family multiplicities `mult` (list per pool of per-row weights).
    The residual matrices are R (n x K); the threshold is the weighted (1-alpha) quantile at every k."""
    K = pools[0].blk["R"].shape[1]
    out = np.full(K, np.inf)
    if rule in ("plain_L", "recent_L", "recw_L", "tib_L", "rho_L", "nc_L", "model"):
        P = pools[0]
        m = mult[0].astype(float)
        age = P.recency_order()
        if rule == "recent_L":
            keep = age < max(0.25, nmin / P.n)
            m = m * keep
        elif rule == "recw_L":
            m = m * 0.5 ** (age / half)
        for j in range(K):
            w = m.copy()
            if rule == "tib_L":
                tz = test["tmsz"][:, j]
                w = w * logit_weights(np.c_[P.dates.astype("int64") / 3.65e2, P.msz[:, j]], np.c_[test["tdates"].astype("int64") / 3.65e2, tz])
            if rule in ("rho_L", "nc_L"):
                out[j] = np.nan
                continue
            sel = w > 0
            if sel.sum() == 0:
                continue
            out[j] = wquantile_stop(P.blk["R"][sel, j], w[sel], alpha, w[sel].mean() if sel.any() else 1.0)
        return out
    raise ValueError(rule)


def run_block(name, board, B, test, Lpool, Wpool, W1pool, alpha, boot, rng, rules, imp):
    """evaluate every rule on one test block; returns records (one per rule x tau2 x bootstrap-summary)"""
    ks = test["ks"]
    K = len(ks)
    Rt = test["R"]
    fam_t = test["fam"]
    ft = {f: i for i, f in enumerate(sorted(set(fam_t)))}
    cit = np.array([ft[f] for f in fam_t])
    pools_def = {"L": Lpool, "W": Wpool}

    def fam_mult(P, rs):
        fams = sorted(set(P.blk["fam"]))
        fi = {f: i for i, f in enumerate(fams)}
        ci = np.array([fi[f] for f in P.blk["fam"]])
        if rs is None:
            return np.ones(P.n)
        cnt = np.bincount(rs.integers(0, len(fams), len(fams)), minlength=len(fams))
        return cnt[ci].astype(float)

    def stop_from(q_by_k, tau2):
        ok = np.where(q_by_k <= tau2)[0]
        return ok[0] if len(ok) else -1

    # per-rule threshold computation for a given resample of pool families
    def rule_q(rule, rs):
        if rule in ("plain_L", "recent_L", "recw_L", "recw10_L", "recw50_L", "tib_L"):
            if Lpool is None:
                return None
            half = {"recw10_L": 0.10, "recw50_L": 0.50}.get(rule, 0.25)
            return thresholds("recw_L" if rule.startswith("recw") else rule, [Lpool], test, alpha, [fam_mult(Lpool, rs)], 0, half=half)
        if rule in ("win_W", "win_WW1"):
            if Wpool is None:
                return None
            m = fam_mult(Wpool, rs)
            out = np.full(K, np.inf)
            for j in range(K):
                v, w = Wpool.blk["R"][:, j], m
                if rule == "win_WW1" and W1pool is not None:
                    m1 = fam_mult(W1pool, rs)
                    v, w = np.r_[v, W1pool.blk["R"][:, j]], np.r_[m, 0.5 * m1]
                sel = w > 0
                out[j] = wquantile_stop(v[sel], w[sel], alpha, w[sel].mean())
            return out
        if rule in ("rho_L", "rho_W", "nc_L", "nc_W", "model"):
            if imp != "fa":
                return None
            if rule == "model":
                return test["PV"].mean(0)
            P = Lpool if rule.endswith("_L") else Wpool
            if P is None:
                return None
            m = fam_mult(P, rs)
            nt = np.maximum(m.sum(), 1)
            out = np.full(K, np.inf)
            pvt = test["PV"].mean(0)
            for j in range(K):
                if rule.startswith("rho"):
                    rho = (m * P.blk["R"][:, j]).sum() / max((m * P.blk["PV"][:, j]).sum(), 1e-12)
                    out[j] = rho * pvt[j]
                else:
                    s = P.blk["R"][:, j] / np.maximum(P.blk["PV"][:, j], 1e-12)
                    sel = m > 0
                    out[j] = wquantile_stop(s[sel], m[sel], alpha, m[sel].mean()) * pvt[j]
            return out
        raise ValueError(rule)

    recs = []
    nt_fam = len(ft)
    for rule in rules:
        q0 = rule_q(rule, None)
        if q0 is None:
            continue
        qb = []
        for b in range(boot):
            qb.append(rule_q(rule, rng))
        tb = [rng.integers(0, nt_fam, nt_fam) for _ in range(boot)]
        for tau2 in TAU2:
            H = (Rt <= tau2).astype(float)                      # n x K indicator
            k0 = stop_from(q0, tau2)
            row = dict(board=board, block=name, imp=imp, rule=rule, alpha=alpha, tau2=tau2, n_test=len(Rt), n_fam_test=nt_fam)
            row["stop"] = int(k0 >= 0)
            row["k_hat"] = ks[k0] if k0 >= 0 else np.nan
            if k0 >= 0:
                row["coverage"] = H[:, k0].mean()
                row["err_over_tau2"] = Rt[:, k0].mean() / tau2
            # bootstrap: share of resamples that stop; coverage and k_hat among those
            cov_b, k_b, st_b = [], [], 0
            for b in range(boot):
                kb = stop_from(qb[b], tau2)
                if kb < 0:
                    continue
                st_b += 1
                cnt = np.bincount(tb[b], minlength=nt_fam)[cit].astype(float)
                cov_b.append((cnt * H[:, kb]).sum() / cnt.sum())
                k_b.append(ks[kb])
            row["stop_rate_boot"] = st_b / boot
            if cov_b:
                row["cov_lo"], row["cov_hi"] = np.percentile(cov_b, [2.5, 97.5])
                row["cov_boot_mean"] = float(np.mean(cov_b))
                row["k_lo"], row["k_hi"] = np.percentile(k_b, [2.5, 97.5])
            # hindsight: smallest k whose realised coverage on the test rows is >= 1 - alpha; and the margin multiplier at plain stop
            cv = H.mean(0)
            hk = np.where(cv >= 1 - alpha)[0]
            row["hindsight_cov_k"] = ks[hk[0]] if len(hk) else np.nan
            hm = np.where(Rt.mean(0) <= tau2)[0]
            row["hindsight_k"] = ks[hm[0]] if len(hm) else np.nan      # smallest k at which the realised mean error meets tau2
            recs.append(row)
    return recs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--alpha", type=float, default=0.2)
    ap.add_argument("--B", type=int, default=300)
    ap.add_argument("--boards", default="")
    ap.add_argument("--imps", default="fa,ens")
    ap.add_argument("--tag", default="")
    ap.add_argument("--hl", default="", help="H6: read the recency-weighted runs (suffix _hl<hl>, e.g. 25) for the temporal and window blocks; the LOFO pool L stays the unweighted run")
    a = ap.parse_args()
    hs = f"_hl{a.hl}" if a.hl else ""
    rng = np.random.default_rng(0)
    rng3 = np.random.default_rng(3)
    allrecs = []
    rules = ["plain_L", "recent_L", "recw_L", "recw10_L", "recw50_L", "tib_L", "win_W", "win_WW1", "rho_L", "rho_W", "nc_L", "nc_W", "model"]
    names = a.boards.split(",") if a.boards else list(BOARDS)
    for board in names:
        if not os.path.exists(f"{RAW}/{board}__window__z_w50{hs}.records.parquet"):
            print("skip", board, "no window run", flush=True)
            continue
        B = BOARDS[board]()
        dates = B.date
        Xd = B.X[B.dense]
        zmean, zsd = Xd.mean(0), Xd.std(0) + 1e-12
        for imp in a.imps.split(","):
            lofo = read_block(f"{RAW}/{board}__lofo__z.records.parquet", imp)
            tmp = read_block(f"{RAW}/{board}__temporal__z{hs}.records.parquet", imp)
            w50 = read_block(f"{RAW}/{board}__window__z_w50{hs}.records.parquet", imp)
            w25 = read_block(f"{RAW}/{board}__window__z_w25{hs}.records.parquet", imp)
            if not lofo["ks"] == tmp["ks"] == w50["ks"] == w25["ks"]:
                print("k grids differ", board, imp, flush=True)
                continue
            blocks = [("B1_temporal", tmp, tmp["rows"], w50, w25), ("B2_pseudo", w50, w50["rows"], w25, None)]
            if not hs and os.path.exists(f"{RAW}/{board}__window__z_w10.records.parquet"):
                w10 = read_block(f"{RAW}/{board}__window__z_w10.records.parquet", imp)      # B3: the window (25%, 50%] with its calibration window (10%, 25%], a block the rule was not designed on
                if w10["ks"] == w25["ks"]:
                    blocks.append(("B3_pseudo", w25, w25["rows"], w10, None))
            for bname, test, cut_rows, Wb, W1b in blocks:
                cut = dates[test["rows"]].min()               # first test date: pools are rows strictly older than the block
                keepL = np.array([(not np.isnat(dates[r])) and dates[r] < cut for r in lofo["rows"]])
                Lb = {k: (v[keepL] if isinstance(v, np.ndarray) and len(v) == len(keepL) else v) for k, v in lofo.items()}
                Lp = Pool(Lb, dates[Lb["rows"]], zmean, zsd) if keepL.sum() >= 10 else None
                Wp = Pool(Wb, dates[Wb["rows"]], zmean, zsd)
                W1p = Pool(W1b, dates[W1b["rows"]], zmean, zsd) if W1b is not None else None
                test = dict(test)
                zt = (test["truth"] - zmean) / zsd
                test["tdates"] = dates[test["rows"]]
                test["tmsz"] = np.stack([(zt * test["M"][:, j]).sum(1) / np.maximum(test["M"][:, j].sum(1), 1) for j in range(len(test["ks"]))], axis=1)
                print(board, imp, bname, "test", len(test["rows"]), "L", None if Lp is None else Lp.n, "W", Wp.n, flush=True)
                allrecs += run_block(bname, board, None, test, Lp, Wp, W1p, a.alpha, a.B, rng if bname != "B3_pseudo" else rng3, rules, imp)   # B3 has its own stream: B1/B2 tables do not change
    d = pd.DataFrame(allrecs)
    os.makedirs("results/tables", exist_ok=True)
    d.to_csv(f"results/tables/stopping_shift{a.tag}.csv", index=False)
    print(len(d))


if __name__ == "__main__":
    main()
