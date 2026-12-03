"""Data for the extrapolation schematic (Fig 2a): one real replicate of one E2 cell (ER n = 4000, d = 16, p = 0.5, sat_frac kappa = 2, gamma = 1, sigma = 1).
The replicate is replicate 0 of the cell's first batch, i.e. the same assignment and noise draw as in results/e02 (batch size as in gatesim.runner.run_cell).
Writes results/schematic/fig2a_units.csv (per unit: z, f, d, noiseless mean, outcome), fig2a_curves.csv (true response curves vs fitted line over f) and fig2a_meta.json."""
import sys
from common import *

sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "experiments"))
from gatesim import estimators as est
from gatesim.mechanisms import Mechanism, draw_noise
from gatesim.runner import Cache, build_design, crc
import importlib.util, types

_c = sys.modules["common"]; sys.modules["common"] = types.SimpleNamespace(main=None)  # experiments/e02 imports its own `common`
_spec = importlib.util.spec_from_file_location("e02_bias_floor", os.path.join(ROOT, "experiments", "e02_bias_floor.py"))
e02_bias_floor = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(e02_bias_floor)
sys.modules["common"] = _c
cells = e02_bias_floor.make_cells()
ci = next(i for i, c in enumerate(cells) if c["graph"]["n"] == 4000 and c["graph"]["d"] == 16 and c["design"]["p"] == 0.5
          and c["mech"]["kind"] == "sat_frac" and c["mech"]["kappa"] == 2.0)
cfg = cells[ci]
cache = Cache()
gkey, (A, info, ctx) = cache.get_graph(cfg["graph"])
n = ctx.n
design = build_design(cfg["design"], A, info, cache, gkey)
mech = Mechanism(**cfg["mech"], seed=crc(gkey, "mech")).bind(ctx)
R = cfg["R"]
B = int(max(5, min(R, 3e6 / (n * 10))))
rng_a = np.random.default_rng([crc(gkey, repr(sorted(cfg["design"].items())), "assign"), 0])
rng_n = np.random.default_rng([crc(gkey, "noise", cfg["sigma"], cfg["rho"]), 0])
Z = design.draw(B, rng_a)
eps = draw_noise(ctx, B, cfg["sigma"], cfg["rho"], rng_n)
mu = mech.mu(Z)
Y = mu + eps
E = ctx.exposures(Z)
X = est.feature_matrix("lin_f", E, ctx, mech)[:, :, 0]
y = Y[:, 0]
b = np.linalg.lstsq(X, y, rcond=None)[0]
truth = mech.truth()
ones, zeros = ctx.exposures(np.ones(n)), ctx.exposures(np.zeros(n))
pred1 = float((est.feature_matrix("lin_f", ones, ctx, mech)[:, :, 0] @ b).mean())
pred0 = float((est.feature_matrix("lin_f", zeros, ctx, mech)[:, :, 0] @ b).mean())
out_dir = os.path.join(RES, "schematic")
os.makedirs(out_dir, exist_ok=True)
pd.DataFrame(dict(unit=np.arange(n), z=E["z"][:, 0], f=E["f"][:, 0], degree=np.asarray(E["d"]).reshape(-1)[:n] if np.ndim(E["d"]) <= 1 else E["d"][:, 0], mu_noiseless=mu[:, 0], y=y)).to_csv(os.path.join(out_dir, "fig2a_units.csv"), index=False)
fg = np.linspace(0, 1, 101)
gam = cfg["mech"]["gamma"]
curves = pd.DataFrame(dict(f=fg, true_z1=1 + 1 + gam * mech.g(fg), true_z0=1 + gam * mech.g(fg), fit_z1=b[0] + b[1] + b[2] * fg, fit_z0=b[0] + b[2] * fg))
curves.to_csv(os.path.join(out_dir, "fig2a_curves.csv"), index=False)
meta = dict(experiment="e02", cell=int(ci), cell_config=cfg, replicate="0 of batch 0 (batch size %d)" % B, definition="y = 1 + a_i(=0) + z + gamma tanh(kappa f)/tanh(kappa) + eps; fit y ~ 1 + z + f (OLS_lin_f)",
            coefficients=dict(intercept=float(b[0]), z=float(b[1]), f=float(b[2])), tau_true=truth["tau"], tau1_true=truth["tau1"], tau0_true=truth["tau0"],
            tau_hat=pred1 - pred0, tau1_hat=pred1, tau0_hat=pred0, error=pred1 - pred0 - truth["tau"],
            f_quantiles={q: float(np.quantile(E["f"][:, 0], q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95)}, mean_degree=float(ctx.dbar),
            share_units_f_ge_0p9=float((E["f"][:, 0] >= .9).mean()), share_units_f_le_0p1=float((E["f"][:, 0] <= .1).mean()))
json.dump(meta, open(os.path.join(out_dir, "fig2a_meta.json"), "w"), indent=1, default=float)
print(json.dumps({k: v for k, v in meta.items() if k != "cell_config"}, indent=1, default=float))
