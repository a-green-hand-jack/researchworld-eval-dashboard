"""E4 analysis (claim C5): can a single run tell whether a rerun would agree? Reads results/e4/*.npz.

Unit of prediction: one run (instance i, run r). Label = non-reproducible if the share of the OTHER R-1 runs whose conclusion equals
run r's is below the pre-stated threshold (top-1 equal share < 0.95; top-3 set Jaccard (mean over others) < 0.80); the diagnostic is
computed from run r alone. Instances are split in two halves by their (random) order: dev (first half) and test (second half).
Scores are oriented 'larger = more reliable'; the prediction target is non-reproducibility, AUROC = P(score of a non-reproducible run <
score of a reproducible one). Single diagnostics have no fitted parameters; the abstention cut is the dev quantile of the score
(abstain on the lowest `rate` of dev scores of the same pooled set) and is applied unchanged to the test half and to held-out datasets.
'logistic' combines [gap, z_cl, z_boot, margin, log2(s/d)] with a logistic regression fitted on the German dev half only.
Run from the repo root: python3 src/e4_analyze.py [results/e4]"""
import glob, json, os, sys
import numpy as np, pandas as pd
from scipy.stats import rankdata
sys.path.insert(0, os.path.dirname(__file__))
from analyze import MODEL_NAME
from measures import gaps

THR = {1: 0.95, 3: 0.8}
FIELDS = ["gap1", "z_cl1", "z_boot1", "gap3", "z_cl3", "z_boot3"]
DIAGS = {1: ["gap", "z_cl", "z_boot", "margin"], 3: ["gap", "z_cl", "z_boot", "margin"]}
RATES = (0.1, 0.2, 0.3)
B = 500


def auc(score, bad):
    """P(score_bad < score_good) with ties 1/2 (score larger = more reliable); nan if one class is empty."""
    nb = int(bad.sum()); ng = len(bad) - nb
    if nb == 0 or ng == 0: return np.nan
    r = rankdata(-score)       # rank by descending reliability: bad runs should have large rank-of-(-score)
    return float((r[bad].sum() - nb * (nb + 1) / 2) / (nb * ng))


def labels(phi, k):
    """(N,R) non-reproducibility indicator and (N,R) leave-one-out agreement of run r with the other runs."""
    N, R, d = phi.shape
    a = np.abs(phi); order = np.argsort(-a, axis=2, kind="stable")
    if k == 1:
        t = order[:, :, 0]
        eq = (t[:, :, None] == t[:, None, :]).astype(float)
    else:
        Z = np.zeros((N, R, d)); np.put_along_axis(Z, order[:, :, :3], 1.0, axis=2)
        I = np.einsum("nrd,nsd->nrs", Z, Z); eq = I / (6 - I)
    idx = np.arange(R); eq[:, idx, idx] = 0
    agree = eq.sum(2) / (R - 1)
    return agree < THR[k] - 1e-12, agree


def load(dirn):
    cells = {}
    for f in sorted(glob.glob(f"{dirn}/*.npz")):
        z = np.load(f, allow_pickle=True); meta = json.load(open(f.replace(".npz", ".json")))
        cells[(meta["dataset"], MODEL_NAME[meta["model"]])] = (z, meta)
    return cells


def table(cells):
    """Long table, one row per (dataset, model, arm, s, k, instance, run)."""
    parts = []
    for (ds, mdl), (z, meta) in cells.items():
        d = meta["d"]; N = len(z["inst"])
        for key in [k for k in z.files if k.startswith("phi__")]:
            _, arm, s = key.split("__"); s = int(s); dg = z[f"diag__{arm}__{s}"]
            for k in (1, 3):
                bad, agree = labels(z[key].astype(np.float64), k)
                names = FIELDS if arm == "B" else ["gap1", "z_perm1", "gap3", "z_perm3"]
                R = bad.shape[1]; ii = np.repeat(np.arange(N), R)
                df = pd.DataFrame(dict(dataset=ds, model=mdl, d=d, arm=arm, s=s, mult=round(s / d, 3), k=k, instance=z["inst"][ii], i=ii,
                                       run=np.tile(np.arange(R), N), non_repro=bad.ravel(), agree_others=agree.ravel(),
                                       margin=np.repeat(z["margin"], R), split=np.where(ii < N // 2, "dev", "test")))
                for j, nm in enumerate(names):
                    if nm.endswith(str(k)): df[nm[:-1]] = dg[:, :, j].ravel().astype(float)
                parts.append(df)
    return pd.concat(parts, ignore_index=True)


def inst_arrays(df, col):
    """(n_instances, runs x levels) arrays of score and label for a frame holding every run of each of its instances."""
    d = df.sort_values(["i", "s", "run"])
    n = d.i.nunique()
    return d[col].values.reshape(n, -1), d.non_repro.values.reshape(n, -1)


def boot_stat(df, col, fn, B=B, seed=0):
    """Point value and cluster-bootstrap (over instances) percentile 95% interval of fn(score, bad) on the test frame."""
    S, Y = inst_arrays(df, col)
    point = fn(S.ravel(), Y.ravel())
    rng = np.random.default_rng(seed); vals = []
    for _ in range(B):
        ix = rng.integers(0, len(S), len(S))
        v = fn(S[ix].ravel(), Y[ix].ravel())
        if not np.isnan(v): vals.append(v)
    ci = (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))) if len(vals) > B // 2 else (np.nan, np.nan)
    return point, ci[0], ci[1]


def main(dirn="results/e4"):
    cells = load(dirn)
    T = table(cells)
    T["log2_budget_over_d"] = np.log2(T.mult)
    Tb = T[T.arm == "B"].copy(); Tb["logistic"] = np.nan
    TRAIN = os.environ.get("E4_TRAIN", "german")
    summ = []
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    # ---- logistic combination fitted on German dev (per conclusion)
    models_lr = {}
    for k in (1, 3):
        tr = Tb[(Tb.dataset == TRAIN) & (Tb.split == "dev") & (Tb.k == k)].dropna(subset=["gap", "z_cl", "z_boot", "margin"])
        if tr.non_repro.nunique() == 2:
            feats = ["gap", "z_cl", "z_boot", "margin", "log2_budget_over_d"]
            sc = StandardScaler().fit(tr[feats]); lr = LogisticRegression(C=1.0, max_iter=1000).fit(sc.transform(tr[feats]), tr.non_repro)
            models_lr[k] = (sc, lr, feats)
    for k, (sc, lr, feats) in models_lr.items():
        m = (Tb.k == k)
        Tb.loc[m, "logistic"] = -lr.decision_function(sc.transform(Tb.loc[m, feats].fillna(0)))   # larger = more reliable
    # oracle rows (need the exact reference, so only where E4 has one: LR, RF, GBDT and every d<=11 cell; not available to a deployed run):
    # oracle_gap = the exact normalised gap of the instance (|phi|(k)-|phi|(k+1))/sum|phi| of the conclusion; oracle_err = minus the absolute
    # error of the run's own normalised gap against it, -|gap_run - gap_exact| (larger = more reliable for both)
    # oracle_z = exact gap / SD over the R runs of the same instance and budget of the paired gap |phi_u|-|phi_v| (u, v = exact rank k and k+1; all /S_exact):
    # the true signal-to-noise ratio of the conclusion, which uses the reference AND the run-to-run spread (computed from the same R runs that define
    # the label, so it is an in-sample ceiling, not an attainable score)
    Tb["oracle_gap"] = np.nan; Tb["oracle_err"] = np.nan; Tb["oracle_z"] = np.nan
    for (ds, mdl), (z, meta) in cells.items():
        if "exact" not in z.files: continue
        ge = {k: np.array([gaps(e, ks=(k,))[f"gap{k}"] for e in z["exact"]]) for k in (1, 3)}
        for k in (1, 3):
            m = (Tb.dataset == ds) & (Tb.model == mdl) & (Tb.k == k)
            Tb.loc[m, "oracle_gap"] = ge[k][Tb.loc[m, "i"].values]
            Tb.loc[m, "oracle_err"] = -(Tb.loc[m, "gap"] - Tb.loc[m, "oracle_gap"]).abs()
            for sb in sorted(Tb.loc[m, "s"].unique()):
                A = np.abs(z[f"phi__B__{int(sb)}"].astype(np.float64)); o = np.argsort(-np.abs(z["exact"]), axis=1, kind="stable")
                u, v = o[:, k - 1], o[:, k]; ii = np.arange(len(A))
                sd = (A[ii, :, u] - A[ii, :, v]).std(axis=1, ddof=1) / np.abs(z["exact"]).sum(1)
                mm = m & (Tb.s == sb)
                Tb.loc[mm, "oracle_z"] = (ge[k] / np.maximum(sd, 1e-12))[Tb.loc[mm, "i"].values]
    Tb["budget_only"] = Tb["log2_budget_over_d"]       # larger budget = more reliable (cell-level, no instance information)
    Tb["always_trust"] = 0.0
    scores = ["gap", "z_cl", "z_boot", "margin", "logistic", "budget_only", "always_trust", "oracle_gap", "oracle_err", "oracle_z"]
    # ---- AUROC and precision at abstention, per (dataset, model, budget, conclusion) and pooled over budgets of a (dataset, model)
    def split_name(ds, sp): return ("held-out dataset " if ds != TRAIN else "") + sp
    for k in (1, 3):
        for (ds, mdl), g in Tb[Tb.k == k].groupby(["dataset", "model"]):
            for level, gg in [("pooled_budgets", g)] + [(f"s={s}", gs) for s, gs in g.groupby("s")]:
                dev, test = gg[gg.split == "dev"], gg[gg.split == "test"]
                if len(test) == 0 or test.non_repro.nunique() < 2: continue
                for sc_name in scores:
                    if sc_name in ("gap", "z_cl", "z_boot", "logistic", "oracle_gap", "oracle_err", "oracle_z") and test[sc_name].isna().all(): continue
                    val, lo, hi = boot_stat(test, sc_name, auc)
                    row = dict(dataset=ds, model=mdl, d=int(g.d.iloc[0]), conclusion=f"top{k}", level=level, diagnostic=sc_name,
                               split=split_name(ds, "test"), n_instances=test.i.nunique(), base_rate=float(test.non_repro.mean()),
                               metric="auroc", value=val, ci_lo=lo, ci_hi=hi)
                    summ.append(row)
                    for rate in RATES:
                        if sc_name == "always_trust": continue
                        cut = np.quantile(dev[sc_name].values, rate) if len(dev) else np.nan
                        def prec(sc, bad, cut=cut):
                            fl = sc <= cut
                            return float(bad[fl].mean()) if fl.sum() else np.nan
                        flagged = (test[sc_name].values <= cut)
                        val, lo, hi = boot_stat(test, sc_name, prec)
                        summ.append(dict(row, metric=f"precision@dev_quantile_{rate}", value=val, ci_lo=lo, ci_hi=hi,
                                         realized_abstention=float(flagged.mean())))
    S = pd.DataFrame(summ)
    keep = [c for c in T.columns if c not in ("run",)]
    inst = (Tb.groupby(["dataset", "model", "d", "arm", "s", "mult", "k", "instance", "i", "split"])
              .agg(non_repro_share=("non_repro", "mean"), agree_others=("agree_others", "mean"), margin=("margin", "first"),
                   gap=("gap", "mean"), z_cl=("z_cl", "mean"), z_boot=("z_boot", "mean")).reset_index())
    os.makedirs(dirn, exist_ok=True)
    inst.to_parquet(f"{dirn}/diagnostics.parquet", index=False)
    S.to_parquet(f"{dirn}/diagnostics_summary.parquet", index=False)
    # permutation arm (D): z_perm vs the clean-arm diagnostics
    Td = T[T.arm == "D"]
    ds_rows = []
    for k in (1, 3):
        for (ds, mdl), g in Td[Td.k == k].groupby(["dataset", "model"]):
            test = g[g.split == "test"]
            if test.non_repro.nunique() < 2: continue
            for nm in ("gap", "z_perm"):
                if nm not in test or test[nm].isna().all(): continue
                val, lo, hi = boot_stat(test, nm, auc)
                ds_rows.append(dict(dataset=ds, model=mdl, conclusion=f"top{k}", level=f"D s={int(g.s.iloc[0])}", diagnostic=nm,
                                    metric="auroc", value=val, ci_lo=lo, ci_hi=hi, n_instances=test.i.nunique(), base_rate=float(test.non_repro.mean())))
    pd.concat([S, pd.DataFrame(ds_rows)], ignore_index=True).to_parquet(f"{dirn}/diagnostics_summary.parquet", index=False)
    adaptive_curve(cells, Tb, dirn)
    print(S.groupby(["metric", "diagnostic"]).value.describe().round(3).to_string())


def adaptive_curve(cells, Tb, dirn):
    """Adaptive policy: run at level L (budget s_L); if the run's z_boot (top-1) is at or below the dev quantile `q` of its level,
    spend one further run at level L+e (e=1: 2x ... see ladder) and answer from it; else answer from the first run. Reproducibility =
    mean over test instances of the all-pairs top-1 agreement among the R independent executions (execution j uses run j at the
    levels it reaches); cost = mean coalitions evaluated (x100 = model evaluations). Fixed policies = run at one level."""
    rows = []
    for (ds, mdl), (z, meta) in cells.items():
        d = meta["d"]; N = len(z["inst"]); half = N // 2
        lv = sorted(int(k.split("__")[2]) for k in z.files if k.startswith("phi__B__"))
        top1 = {s: np.argmax(np.abs(z[f"phi__B__{s}"]), axis=2) for s in lv}            # (N,R)
        zb = {s: z[f"diag__B__{s}"][:, :, 2] for s in lv}                                # z_boot top-1
        R = top1[lv[0]].shape[1]
        fixed_rp, ad_rows = {}, []          # per-instance vectors for the cluster bootstrap of the gain over a same-cost fixed run
        def repro(final):                                                                 # (n,R) -> per-instance all-pairs agreement
            eq = (final[:, :, None] == final[:, None, :]); iu = np.triu_indices(R, 1)
            return eq[:, iu[0], iu[1]].mean(1)
        for a, s in enumerate(lv):
            rp = repro(top1[s][half:]); fixed_rp[s] = rp
            rows.append(dict(dataset=ds, model=mdl, policy="fixed", start_s=s, escalate_to_s=np.nan, q=np.nan, mean_coalitions=float(s),
                             mean_evals=float(s) * 100, reproducibility=float(rp.mean()), pass_share=float((rp >= 0.95).mean()), n_instances=len(rp)))
            for e in (1, 2):
                if a + e >= len(lv): continue
                s2 = lv[a + e]
                for q in (0.1, 0.2, 0.3, 0.5, 0.7):
                    cut = np.quantile(zb[s][:half].ravel(), q)
                    flag = zb[s][half:] <= cut
                    final = np.where(flag, top1[s2][half:], top1[s][half:])
                    cost = s + flag.mean() * s2
                    rp = repro(final); ad_rows.append((len(rows), s, s2, rp, flag.mean(1)))
                    rows.append(dict(dataset=ds, model=mdl, policy="adaptive", start_s=s, escalate_to_s=s2, q=q, mean_coalitions=float(cost),
                                     mean_evals=float(cost) * 100, reproducibility=float(rp.mean()), pass_share=float((rp >= 0.95).mean()),
                                     n_instances=len(rp), flag_rate=float(flag.mean())))
        # gain = reproducibility of the adaptive policy minus the reproducibility of ONE run at the same mean cost (linear interpolation in
        # log2 budget between the measured fixed levels); 95% percentile CI from B=1000 resamples of the test instances (cluster unit)
        n = len(next(iter(fixed_rp.values()))); lvs = np.array(sorted(fixed_rp)); lx = np.log2(lvs.astype(float)); rng = np.random.default_rng(0)
        idxs = rng.integers(0, n, (1000, n))
        fm = np.stack([fixed_rp[s_][idxs].mean(1) for s_ in lvs], 1)                      # (B, levels)
        for ri, s_, s2_, rp, fl in ad_rows:
            cost_b = s_ + fl[idxs].mean(1) * s2_; adapt_b = rp[idxs].mean(1)
            fx_b = np.array([np.interp(np.log2(c), lx, f, left=np.nan, right=np.nan) for c, f in zip(cost_b, fm)])
            g_b = adapt_b - fx_b
            rows[ri]["gain"] = float(rows[ri]["reproducibility"] - np.interp(np.log2(rows[ri]["mean_coalitions"]), lx, [fixed_rp[x].mean() for x in lvs], left=np.nan, right=np.nan))
            ok = np.isfinite(g_b)
            rows[ri]["gain_lo"], rows[ri]["gain_hi"] = (float(np.percentile(g_b[ok], 2.5)), float(np.percentile(g_b[ok], 97.5))) if ok.sum() > 100 else (np.nan, np.nan)
    A = pd.DataFrame(rows)
    # the alternative with the same expected cost: ONE run at that budget, reproducibility interpolated linearly in log2(budget)
    # between the measured fixed levels of the same (dataset, model); only inside the measured range
    A["fixed_same_cost"] = np.nan
    for (ds, mdl), g in A.groupby(["dataset", "model"]):
        f = g[g.policy == "fixed"].sort_values("start_s")
        m = (A.dataset == ds) & (A.model == mdl) & (A.policy == "adaptive")
        x = np.log2(A.loc[m, "mean_coalitions"].values)
        v = np.interp(x, np.log2(f.start_s.values), f.reproducibility.values, left=np.nan, right=np.nan)
        A.loc[m, "fixed_same_cost"] = v
    A.to_parquet(f"{dirn}/adaptive_curve.parquet", index=False)
    return A


if __name__ == "__main__":
    main(*sys.argv[1:])
