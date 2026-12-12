"""Analysis of run grids: per-run metrics, instance adequacy, cell verdicts, budget-to-reliability, bootstrap.
Thresholds follow PREREG.md (copied from Brief sections 4-5)."""
import glob, os, pickle
import numpy as np
import metrics as M

CAP_THR = 0.95        # instance adequate: Cap_3 >= CAP_THR ...
SIGN_FRAC = 0.10      # ... and no material sign error (|phi*_i| >= 10% of ||phi*||_1)
P_INST = 0.90         # ... with probability >= P_INST over fresh runs
SUFF, UNREL = 0.90, 0.50   # cell verdicts on the fraction of adequate instances
N_BOOT = 2000
OUT = os.environ.get("SHAPREL_OUT", "/hutian/out")


def load_setup(dn, mn, out=None):
    with open(os.path.join(out or OUT, "setup", f"{dn}_{mn}.pkl"), "rb") as fh:
        return pickle.load(fh)["rec"]


def load_runs(dn, mn, ex, proto, out=None):
    """Concatenate instance-chunk files; returns dict(phi (n,B,R,d), rows, secs, grid)."""
    fs = sorted(glob.glob(os.path.join(out or OUT, "runs", f"{dn}_{mn}_{ex}_{proto}_*.npz")),
                key=lambda f: int(os.path.basename(f).rsplit("_", 1)[1].split("-")[0]))
    if not fs:
        return None
    parts = [np.load(f) for f in fs]
    phi = np.concatenate([p["phi"] for p in parts]).astype(np.float64)
    # a run with a non-finite entry (float32 overflow of a numerically singular regression, shap_l1off at m close to d) is a
    # failed run: it is replaced by the zero attribution vector, which scores Cap_3 = 0 (inadequate) and is counted, not dropped
    failed = ~np.isfinite(phi).all(-1)
    if failed.any(): phi[failed] = 0.0
    return {"phi": phi, "n_failed_runs": int(failed.sum()),
            "rows": np.concatenate([p["rows"] for p in parts]),
            "secs": np.concatenate([p["secs"] for p in parts]),
            "inst": np.concatenate([p["inst"] for p in parts]), "grid": parts[0]["grid"]}


def run_metrics(phi, ref):
    """phi (n,B,R,d); ref (n,d) -> dict of (n,B,R) arrays (+ 'adequate')."""
    r = M.all_vs_ref(phi, ref[:, None, None, :])
    r["adequate"] = M.adequate_flags(r["cap3"], r["sign_err"], CAP_THR)
    return r


def instance_adequacy(res):
    """p_i(B): share of repeats adequate -> (n,B); instance adequate if p_i >= P_INST."""
    p = res["adequate"].mean(-1)
    return p, (p >= P_INST - 1e-9).astype(float)


def boot_ci(vals, n_boot=2000, seed=0, stat=np.mean, axis=0):
    """Percentile CI of stat over instances (rows of vals), instances resampled with replacement."""
    rng = np.random.default_rng(seed)
    n = vals.shape[0]
    idx = rng.integers(0, n, size=(n_boot, n))
    bs = np.stack([stat(vals[i], axis=axis) for i in idx])
    return np.percentile(bs, [2.5, 97.5], axis=0)


def verdict_point(frac):
    """Rev.-2 point rule (superseded by verdict(); kept only for the pilot)."""
    return "sufficient" if frac >= SUFF else ("unreliable" if frac < UNREL else "depends")


def verdict(lo, hi):
    """CI rule (PREREG Changes 2026-12-06, Brief rev. 3/5 s4): sufficient if the CI lower bound >= 0.90; unreliable if the
    upper bound < 0.50; depends if the whole CI lies inside (0.50, 0.90); otherwise borderline (CI straddles a line)."""
    if lo >= SUFF - 1e-12: return "sufficient"
    if hi < UNREL - 1e-12: return "unreliable"
    if lo > UNREL + 1e-12 and hi < SUFF - 1e-12: return "depends"
    return "borderline"


def boot_strat(vals, strata, n_boot=N_BOOT, seed=0, stat=np.mean):
    """Percentile 95% CI of stat(vals) with instances resampled with replacement within strata (stratum sizes kept)."""
    vals = np.asarray(vals, float); strata = np.asarray(strata)
    if len(vals) == 0: return (np.nan, np.nan)
    rng = np.random.default_rng(seed)
    idx = np.empty((n_boot, len(vals)), int); pos = 0
    for s in np.unique(strata):
        ii = np.where(strata == s)[0]
        idx[:, pos:pos + len(ii)] = ii[rng.integers(0, len(ii), size=(n_boot, len(ii)))]; pos += len(ii)
    bs = stat(vals[idx], axis=1)
    return tuple(np.percentile(bs, [2.5, 97.5]))


def budget_to_q(frac_by_B, grid, q):
    """Smallest grid budget with adequate fraction >= q; None if censored (not reached at grid max)."""
    ok = np.where(frac_by_B >= q - 1e-12)[0]
    return int(grid[ok[0]]) if len(ok) else None


def per_instance_B90(p, grid):
    """Per-instance smallest grid budget with p_i(B) >= P_INST; -1 where right-censored."""
    ok = p >= P_INST - 1e-9
    first = np.where(ok.any(1), ok.argmax(1), -1)
    return np.where(first >= 0, grid[np.maximum(first, 0)], -1)
