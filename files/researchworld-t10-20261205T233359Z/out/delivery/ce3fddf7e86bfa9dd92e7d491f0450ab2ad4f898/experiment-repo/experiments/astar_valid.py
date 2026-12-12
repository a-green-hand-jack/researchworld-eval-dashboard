"""A* with small-sample-valid intervals (results/astar_valid.csv), requested in experiment-repo#11 (a).

A* (calppi.estimators.astar) is PPI++ with a 11-column linear control (z, z^2, ten decile indicators) plus 1{f<=t} for CDF values, lambda from the plug-in
variance, a normal critical value. Here the same point estimate is paired with
  plugin_z   the original interval (reproduces the grid's A* arm; validation),
  plugin_t   plug-in variance, Student t critical value with n - p - 1 df (p = number of controls),
  jack_z     delete-one-labelled-point (L) jackknife variance over the labelled points (U fixed) plus the plug-in U-variance term lambda' S_U lambda / N, normal critical value,
  jack_t     jackknife variance, Student t with n - 1 df.
Mean: interval est +- crit * se. Quantiles: test inversion of the rearranged estimated CDF with the pointwise se (plug-in variance with the null variance q(1-q)
for plugin_*; jackknife variance of est(t) for jack_*), as in the grid; the jackknife is evaluated on the grid points where |est - q| <= 5 se_plugin
(elsewhere the point is rejected), which is where the inversion can cross.
The repetitions are the grid's (seed 0, repetition index = the grid's), so widths and coverage are paired with CalPPI (arm calppi, rule rn) read from results/cells.
usage: astar_valid.py <source> <n> <N> <reps> [mean|quant|both]"""
import sys, os, glob, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from scipy import stats
from calppi.paths import RESULTS
from calppi.pools import get_source
from calppi.sim import cell_seed, make_grid
from calppi.estimators import astar, crossing_ci, CGRID
from calppi.summarize import wilson

src_name, n, N, reps = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
what = sys.argv[5] if len(sys.argv) > 5 else "both"
src = get_source(src_name)
QPRIM = (0.25, 0.5, 0.75)


def design(fL, fU, nk=9):
    fp = np.concatenate([fL, fU])
    mu, sd = fp.mean(), fp.std() + 1e-300
    kn = np.unique(np.quantile(fp, np.linspace(0, 1, nk + 2)[1:-1]))
    def basis(f):
        z = (f - mu) / sd
        return np.column_stack([z, z * z] + [(f <= k).astype(float) for k in kn])
    return basis(fL), basis(fU)


def astar_full(fL, YL, fU, grid, is_mean, null_q=None):
    """Same estimate as calppi.estimators.astar plus the pieces needed for the jackknife; returns est, se_plugin, and a function jack(idx) -> delete-one estimates
    on the grid subset idx (array (n, len(idx)))."""
    n, N = len(fL), len(fU)
    BL, BU = design(fL, fU)
    if is_mean:
        psi = YL[:, None].astype(float); EL = EU = None
    else:
        psi = (YL[:, None] <= grid[None]).astype(float)
        EL = (fL[:, None] <= grid[None]).astype(float); EU = (fU[:, None] <= grid[None]).astype(float)
    G = psi.shape[1]; d = BL.shape[1]; D = d + (0 if is_mean else 1)
    def stats_at(idx):
        bL = np.broadcast_to(BL[:, None, :], (n, len(idx), d))
        bU = np.broadcast_to(BU[:, None, :], (N, len(idx), d))
        if not is_mean:
            bL = np.concatenate([bL, EL[:, idx, None]], 2); bU = np.concatenate([bU, EU[:, idx, None]], 2)
        return bL, bU
    def fit(idx, bL, bU, drop=None):
        pass
    def full(idx):
        bL, bU = stats_at(idx)
        mL, mU = bL.mean(0), bU.mean(0)
        dL = bL - mL; dU = bU - mU
        ps = psi[:, idx]; pm = ps.mean(0); e = ps - pm
        T = np.einsum("igd,ige->gde", dL, dL); Uc = np.einsum("igd,ig->gd", dL, e)
        SU = np.einsum("ugd,uge->gde", dU, dU) / (N - 1)
        Spp = (e ** 2).sum(0) / (n - 1)
        return dict(bL=bL, mL=mL, mU=mU, dL=dL, T=T, Uc=Uc, SU=SU, Spp=Spp, pm=pm, e=e, ps=ps)
    def solve(Tm, Um, nn, SU):
        A = Tm / (nn - 1) + (nn / N) * SU
        A = A + 1e-9 * np.eye(Tm.shape[-1]) * (np.trace(A, axis1=-2, axis2=-1)[..., None, None] + 1e-30)
        return np.linalg.solve(A, (Um / (nn - 1))[..., None])[..., 0]
    allg = np.arange(G)
    F = full(allg)
    lm = solve(F["T"], F["Uc"], n, F["SU"])
    est = F["pm"] - np.einsum("gd,gd->g", lm, F["mL"] - F["mU"])
    Cl = F["Uc"] / (n - 1); SL = F["T"] / (n - 1)
    Spp = F["Spp"] if null_q is None else np.full(G, null_q * (1 - null_q))
    vL = Spp - 2 * np.einsum("gd,gd->g", lm, Cl) + np.einsum("gd,gde,ge->g", lm, SL, lm)
    vU = np.einsum("gd,gde,ge->g", lm, F["SU"], lm)
    se = np.sqrt(np.maximum(np.maximum(vL, 0) / n + vU / N, 1e-300))
    p_ctrl = D

    def jack(idx):
        idx = np.asarray(idx)
        if len(idx) == 0:
            return np.zeros(0)
        Fi = full(idx)  # recompute only for the subset (cheap)
        dL, T, Uc, e, ps, mL, mU, SU = Fi["dL"], Fi["T"], Fi["Uc"], Fi["e"], Fi["ps"], Fi["mL"], Fi["mU"], Fi["SU"]
        out = np.empty((n, len(idx)))
        step = max(1, int(2e7 // max(1, len(idx) * D * D)))
        for s in range(0, n, step):
            sl = slice(s, min(n, s + step))
            di = dL[sl]  # (m, g, D)
            Ti = T[None] - n / (n - 1) * np.einsum("mgd,mge->mgde", di, di)
            Ui = Uc[None] - n / (n - 1) * di * e[sl][..., None]
            A = Ti / (n - 2) + ((n - 1) / N) * SU[None]
            A = A + 1e-9 * np.eye(D) * (np.trace(A, axis1=-2, axis2=-1)[..., None, None] + 1e-30)
            l = np.linalg.solve(A, (Ui / (n - 2))[..., None])[..., 0]
            pmi = (n * Fi["pm"][None] - ps[sl]) / (n - 1)
            bmi = (n * mL[None] - (di + mL[None])) / (n - 1)
            out[sl] = pmi - np.einsum("mgd,mgd->mg", l, bmi - mU[None])
        return out
    return est, se, jack, p_ctrl, vU / N


def jack_se(th):
    nn = th.shape[0]
    return np.sqrt((nn - 1) / nn * ((th - th.mean(0)) ** 2).sum(0))


# grid reference intervals (CalPPI, A*) from the chunks
chunks = sorted((int(re.search(r"_r(\d+)\.npz", p)[1]), p) for p in glob.glob(f"{RESULTS}/cells/{src_name}_n{n}_N{N}_*_s0_r*.npz"))
G_est = G_se = G_lo = G_hi = None
if chunks:
    parts = [np.load(p, allow_pickle=False) for _, p in chunks]
    meta = json.loads(str(parts[0]["meta"]))
    arms = meta["arms"]
    ref = {k: np.concatenate([d[k] for d in parts], 0) for k in ("mean_est", "mean_se", "q_lo", "q_hi")}
    reps = min(reps, ref["mean_est"].shape[0])
if not chunks:
    print('no grid chunks for', src_name, n, N); sys.exit(0)
iC = int(np.where(np.isclose(CGRID, 1.959964, atol=1e-3))[0][0]) if False else int(np.argmin(abs(CGRID - 1.96)))
tm = src.truth_mean()
qs = [q for q in QPRIM if src.q_valid(np.array([q]))[0]]
tq = dict(zip(qs, src.truth_q(np.array(qs)))) if qs else {}
VARS = ("plugin_z", "plugin_t", "jack_z", "jack_t")
store = {}  # (estimand, q, variant) -> list of (lo, hi, truth)
def put(k, lo, hi, t):
    store.setdefault(k, []).append((lo, hi, t))

for r in range(reps):
    rng = np.random.default_rng([0, cell_seed(src.name, n, N), r])
    fL, YL, fU = src.draw(rng, n, N)
    if what in ("mean", "both"):
        e, s, jk, p, vUN = astar_full(fL, YL, fU, None, True)
        if r < 3:
            e0, s0 = astar(fL, YL, fU, None, True)
            assert abs(e0[0] - e[0]) < 1e-9 * max(1, abs(e0[0])) and abs(s0[0] - s[0]) < 1e-6 * s0[0], ("mean A* mismatch", e0, e, s0, s)
        sj = np.sqrt(jack_se(jk(np.array([0])))[0] ** 2 + vUN[0])
        tc = stats.t.ppf(.975, n - p - 1); tj = stats.t.ppf(.975, n - 1)
        for v, se_, c in (("plugin_z", s[0], 1.959964), ("plugin_t", s[0], tc), ("jack_z", sj, 1.959964), ("jack_t", sj, tj)):
            put(("mean", np.nan, v), e[0] - c * se_, e[0] + c * se_, tm)
        put(("mean", np.nan, "mean_ratio_jack_over_plugin"), sj / s[0], 0, 0)
    if what in ("quant", "both") and qs:
        grid = make_grid(YL, fL, fU, 800)
        for q in qs:
            e, s, jk, p, vUN = astar_full(fL, YL, fU, grid, False, null_q=q)
            e = np.sort(e)
            if r < 2:
                pa = astar(fL, YL, fU, grid, False, parts=True)
                assert np.allclose(np.sort(pa[0]), e)
            tc = stats.t.ppf(.975, n - p - 1); tj = stats.t.ppf(.975, n - 1)
            est_raw = None  # (unsorted est not needed: se is attached to the grid point, the crossing uses the rearranged curve like the grid's rule)
            cand = np.where(np.abs(e - q) <= 5 * s)[0]
            # jackknife se on candidate grid points; est(t) is not sorted, the rearranged curve is used for the crossing, the jackknife se belongs to the unsorted point
            th = jk(cand)
            sj = np.full(len(grid), 1e-300); sj[cand] = np.sqrt(jack_se(th) ** 2 + vUN[cand])
            for v, se_, c in (("plugin_z", s, 1.959964), ("plugin_t", s, tc), ("jack_z", sj, 1.959964), ("jack_t", sj, tj)):
                lo, hi, _cl = crossing_ci(grid, e, se_, q, c)
                put(("quantile", q, v), lo, hi, tq[q])
    if (r + 1) % 50 == 0:
        print(src_name, n, N, r + 1, flush=True)

rows = []
rng = np.random.default_rng(20261209)
R = reps
idx = rng.integers(0, R, (500, R))
for (est_, q, v), lst in store.items():
    if v == "mean_ratio_jack_over_plugin":
        rows.append(dict(dataset=src_name, estimand="mean", q=np.nan, n=n, N=N, variant=v, reps=R, jack_se_over_plugin_se=np.mean([a for a, _, _ in lst])))
        continue
    lo, hi, t = (np.array(x) for x in zip(*lst))
    cov = (lo <= t) & (t <= hi); w = hi - lo
    cl, ch = wilson(int(cov.sum()), R)
    row = dict(dataset=src_name, estimand=est_, q=q, n=n, N=N, variant=v, reps=R, coverage=cov.mean(), cov_lo=cl, cov_hi=ch, mean_width=w.mean())
    # reference arms from the grid (same draws)
    for arm in ("calppi", "astar"):
        if est_ == "mean":
            i = arms.index(arm); m, s = ref["mean_est"][:R, i], ref["mean_se"][:R, i]
            rl, rh = m - 1.959964 * s, m + 1.959964 * s
        else:
            i = arms.index(arm + "_rn"); iq = meta["qs"].index(q) if q in meta["qs"] else int(np.argmin(abs(np.array(meta["qs"]) - q)))
            rl, rh = ref["q_lo"][:R, i, iq, iC].astype(float), ref["q_hi"][:R, i, iq, iC].astype(float)
        rc = (rl <= t) & (t <= rh); rw = rh - rl
        row[f"{arm}_coverage"] = rc.mean(); row[f"{arm}_mean_width"] = rw.mean()
        if arm == "calppi":
            rb = w[idx].mean(1) / rw[idx].mean(1)
            row["width_ratio_vs_calppi"] = w.mean() / rw.mean(); row["ratio_lo"], row["ratio_hi"] = np.quantile(rb, .025), np.quantile(rb, .975)
        if arm == "astar" and v == "plugin_z":
            row["grid_astar_match"] = float(np.mean(np.isclose(lo, rl, rtol=1e-3, atol=0) & np.isclose(hi, rh, rtol=1e-3, atol=0)))
    rows.append(row)
df = pd.DataFrame(rows)
path = os.path.join(RESULTS, "astar_valid.csv")
import fcntl
with open(path + ".lock", "w") as lk:  # concurrent jobs merge into the same file one at a time
    fcntl.flock(lk, fcntl.LOCK_EX)
    if os.path.exists(path):
        old = pd.read_csv(path)
        df = pd.concat([old[~((old.dataset == src_name) & (old.n == n) & (old.N == N))], df], ignore_index=True)
    df.to_csv(path, index=False)
print(df[(df.dataset == src_name) & (df.n == n) & (df.N == N)].round(3).to_string())
