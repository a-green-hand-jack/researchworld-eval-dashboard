"""Existing selection+prediction baselines, run through the `benchpred` classes (pinned commit 55faff49) on the same
splits/n grid as scripts/10_run.py:
   anchor      = AnchorPointsWeightedPred (k-medoids anchors, cluster-size weights)           [as published]
   irt_anchor  = GPIRTPred (tinyBenchmarks gp-IRT)  [IRT training replaced, see FastIRT]
   metabench   = MetaBench (Fisher-information item choice per ability quantile + GAM) [2PL fit replaced, see fast_fit_irt]
Both substitutions only replace the *training of the IRT parameters* (the published training is pyro SVI with 2000 epochs,
or a gradient-free 2N-parameter L-BFGS: both infeasible on a CPU for N up to 12k items); item choice, ability estimation,
blending and GAM are the published code.
  python -I code/scripts/15_run_benchpred.py BENCH PROTO OUTDIR [S seeds] [ns] [methods]
"""
import sys, os, time, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.environ.get("BP_PKG", "data/bp"))
import numpy as np, torch
torch.set_num_threads(2)
from bpred import data, splits
import benchpred
from benchpred import tiny_bench, metabench

_cache = {}
def _key(X, *extra):
    return hashlib.md5(np.ascontiguousarray(X).tobytes()).hexdigest() + str(extra)


def torch_irt(X, dims, steps, seed, per_dim_diff=True, lr=0.05):
    """MAP fit of a multidimensional 2PL model z_mi = a_i . th_m - b_i (benchpred's item_curve up to the D-scaling of b) with N(0,1) priors."""
    g = torch.Generator().manual_seed(seed)
    M, N = X.shape
    Xt = torch.tensor(X, dtype=torch.float32)
    th = (0.1 * torch.randn(M, dims, generator=g)).requires_grad_()
    a = (0.1 * torch.randn(N, dims, generator=g) + 0.5).requires_grad_()
    b = torch.zeros(N, dims if per_dim_diff else 1, requires_grad=True)
    opt = torch.optim.Adam([th, a, b], lr=lr)
    for it in range(steps):
        opt.zero_grad()
        z = th @ a.T - b.sum(1)[None]
        loss = torch.nn.functional.binary_cross_entropy_with_logits(z, Xt, reduction="sum") \
            + 0.5 * (th ** 2).sum() + 0.5 * (a ** 2).sum() + 0.5 * (b ** 2).sum()
        loss.backward(); opt.step()
    return a.detach().numpy().astype(np.float64), b.detach().numpy().astype(np.float64)


class FastTrainer:
    """Drop-in for py_irt IrtModelTrainer: exposes best_params = {'disc': (N,D), 'diff': (N,D)}."""
    STEPS = 400
    def __init__(self, config, dataset):
        self.config = config; self.dataset = dataset; self.best_params = None
    def train(self, device="cpu"):
        n_sub = len(self.dataset.subject_ids); n_items = len(self.dataset.item_ids)
        X = np.zeros((n_sub, n_items), np.float32)
        X[self.dataset.observation_subjects, self.dataset.observation_items] = self.dataset.observations
        k = _key(X, self.config.dims, self.config.seed, FastTrainer.STEPS)
        if k not in _cache:
            a, b = torch_irt(X, self.config.dims, FastTrainer.STEPS, self.config.seed, per_dim_diff=False)
            # benchpred's item_curve sums (a*theta - b) over the D dimensions, i.e. z = a.theta - D*b: store b_i / D
            _cache[k] = {"disc": a, "diff": b / self.config.dims}
        self.best_params = _cache[k]

tiny_bench.IrtModelTrainer = FastTrainer


def fast_fit_irt(X, irt_type="2PL", n_iters=2):
    k = _key(X, "meta")
    if k not in _cache:
        a, b = torch_irt(X.astype(np.float32), 1, 600, 0, per_dim_diff=False, lr=0.05)
        # same parametrisation as benchpred.metabench: p = sigmoid(a (theta - b)); our z = a*th - bb  => b = bb / a
        a1 = np.clip(a[:, 0], 0.01, 5.0); b1 = np.clip(b[:, 0] / np.maximum(a[:, 0], 1e-3), -4, 4)
        _cache[k] = {"a": a1, "b": b1}
    return _cache[k]

metabench.fit_irt = fast_fit_irt


def estimate_abilities_fixed(params, X_sub, method="MAP"):
    """benchpred.metabench.estimate_abilities verbatim except `theta_hat[i] = res.x[0]` (the published line assigns a
    length-1 array to a scalar slot, which raises under numpy >= 2.4)."""
    from scipy.optimize import minimize
    from scipy.special import expit
    a, b = params["a"], params["b"]
    n, m = X_sub.shape; eps = 1e-8; theta_hat = np.zeros(n)
    def negloglik(th, xi):
        p = expit(a * (th - b))
        return -np.sum(xi * np.log(p + eps) + (1 - xi) * np.log(1 - p + eps))
    for i in range(n):
        res = minimize(negloglik, x0=0.0, args=(X_sub[i],), bounds=[(-4.0, 4.0)], method="L-BFGS-B")
        theta_hat[i] = res.x[0]
    return theta_hat

metabench.estimate_abilities = estimate_abilities_fixed
REG = {"anchor": "anchor_points_weighted", "irt_anchor": "gpirt", "metabench": "metabench"}

if __name__ == "__main__":
    bench, proto, outdir = sys.argv[1:4]
    S = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    ns = [int(x) for x in sys.argv[5].split(",")] if len(sys.argv) > 5 else [25, 50, 100, 200]
    methods = sys.argv[6].split(",") if len(sys.argv) > 6 else list(REG)
    X, names = data.load(bench); M, N = X.shape; acc = X.mean(1)
    os.makedirs(f"{outdir}/{bench}", exist_ok=True)
    if proto == "extrap":
        plans = [(0, *splits.extrap_topk(acc))]
    elif proto == "bp_extrap":
        plans = [(0, *splits.bp_extrap(acc))]
    elif proto in ("interp_family", "interp_family2"):
        g = data.groups(names)
        if g is None:
            print("no model names for", bench); sys.exit(0)
        base = 7000 if proto == "interp_family" else 7100
        plans = [(r, *splits.interp_family(g, np.random.default_rng(base + r))) for r in range(4)]
    elif proto == "bp_interp":
        plans = [(r, *splits.bp_interp(M, np.random.default_rng(8000 + r))) for r in range(4)]
    for (r, src, tst) in plans:
        for n in ns:
            f = f"{outdir}/{bench}/bpm_{proto}_s{r}_n{n}.npz"
            if os.path.exists(f): continue
            t0 = time.time(); out = {}
            for m in methods:
                Sm = 1 if m == "metabench" else S                  # metabench is deterministic given the source set
                est = np.full((Sm, len(tst)), np.nan, np.float32); nused = np.zeros(Sm, np.int32)
                for s in range(Sm):
                    obj = benchpred.all_methods[REG[m]]()
                    kw = dict(epochs=1) if m == "irt_anchor" else {}
                    obj.fit(X[src], n, seed=1000 * r + s, **kw)
                    cs = np.asarray(obj.get_coreset())
                    est[s] = obj.predict(X[tst][:, cs]); nused[s] = len(cs)     # realised coreset size (metabench may use fewer than n)
                out[m] = est; out[m + "_n"] = nused
            np.savez_compressed(f, src=src, tst=tst, N=N, n=n, theta=X[tst].mean(1).astype(np.float32), **out)
            print(f"{bench} {proto} split{r} n={n} T={len(tst)} Ms={len(src)} {time.time()-t0:.0f}s", flush=True)
