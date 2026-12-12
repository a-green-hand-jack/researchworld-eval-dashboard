"""E0 sanity tests: ground truth, unbiasedness under the correct model, H1 closed form, Hajek unbiasedness,
analytic projection bias for d-regular graphs. Prints PASS/FAIL lines; writes results/e0_tests.txt."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "code")
from netgate.sim import *
out = []
def check(name, ok, msg): out.append(f"{'PASS' if ok else 'FAIL'} {name}: {msg}"); print(out[-1])

rng = np.random.default_rng(0)
# 1. ground truth equals mean(y(1)-y(0)) computed by the simulator's own outcome function (graph with isolates)
g = make_graph(dict(fam="dcsbm", n=3000, d=1.5), rng); gf = make_g(("exp", 3.0))
def y_of(z, gamma=1.0):
    _, x = g.expo(z); return z + gamma * gf(x)
t_emp = (y_of(np.ones(g.n)) - y_of(np.zeros(g.n))).mean()
check("truth", abs(t_emp - true_gate(g, 1.0)) < 1e-12 and g.nz.mean() < 1, f"emp {t_emp:.6f} vs true_gate {true_gate(g,1.0):.6f}, share non-isolated {g.nz.mean():.3f}")

# 2. correct linear model: ols_frac unbiased
spec = dict(graph=dict(fam="dcsbm", n=2000, d=10), design=dict(kind="bern", p=.3), mech=("exp", 0.0), gamma=1.0, noise=dict(sigma=1.0))
df = pd.DataFrame(run_cell(spec, ["ols_frac", "oracle"], 10, 100, 1, diag=False, proj=False))
for e in ["ols_frac", "oracle"]:
    err = df[e] - df.truth; se = err.groupby(df.gi).mean().std() / np.sqrt(10)
    check(f"unbiased_{e}", abs(err.mean()) < 3.5 * max(se, err.std() / np.sqrt(len(df))), f"bias {err.mean():+.4f}, se {max(se, err.std()/np.sqrt(len(df))):.4f}")

# 3. oracle unbiased under convex mechanism where OLS is biased
spec = dict(graph=dict(fam="dcsbm", n=2000, d=10), design=dict(kind="bern", p=.2), mech=("exp", 4.0), gamma=1.0, noise=dict(sigma=1.0))
df = pd.DataFrame(run_cell(spec, ["ols_frac", "oracle"], 10, 100, 2, diag=False, proj=True))
eo = df.oracle - df.truth; ef = df.ols_frac - df.truth
check("oracle_unbiased_convex", abs(eo.mean()) < 4 * eo.std() / np.sqrt(len(df)), f"oracle bias {eo.mean():+.4f} (se {eo.std()/np.sqrt(len(df)):.4f}); ols_frac bias {ef.mean():+.3f} vs projection pred {(df.proj_tau-df.truth).mean():+.3f}")

# 4. H1 closed form on ~regular graph: RMSE vs sigma*sqrt((1+d)/(n p (1-p))) and vs exact D'(X'X)^-1 D
spec = dict(graph=dict(fam="reg", n=4000, d=20), design=dict(kind="bern", p=.5), mech=("exp", 0.0), gamma=1.0, noise=dict(sigma=1.0))
df = pd.DataFrame(run_cell(spec, ["ols_frac"], 4, 250, 3, diag=True, intervals=False, proj=False))
rm = np.sqrt(((df.ols_frac - df.truth) ** 2).mean()); pred = np.sqrt((1 + df.dbar.mean()) / (4000 * .25))
check("H1_closed_form", abs(rm / pred - 1) < 0.1, f"rmse {rm:.4f}, formula {pred:.4f}, ratio {rm/pred:.3f}; mean HC1 SE {df.se_hc.mean():.4f}")

# 5. Hajek full exposure unbiased (small degree so exposures are common)
spec = dict(graph=dict(fam="dcsbm", n=4000, d=3), design=dict(kind="bern", p=.5), mech=("exp", 3.0), gamma=1.0, noise=dict(sigma=1.0))
df = pd.DataFrame(run_cell(spec, ["hajek_full"], 5, 200, 4, diag=False, proj=False)).dropna(subset=["hajek_full"])
e = df.hajek_full - df.truth
check("hajek_unbiased", abs(e.mean()) < 4 * e.std() / np.sqrt(len(df)) + 0.01, f"bias {e.mean():+.4f} se {e.std()/np.sqrt(len(df)):.4f} (n={len(df)})")

# 6. analytic projection bias for d-regular, g(x)=x^2: slope c(2p+(1-2p)/d)  =>  tau* = b + c(2p+(1-2p)/d) (Brief, rev 2)
res = []
for p in (.2, .5, .8):
    spec = dict(graph=dict(fam="reg", n=4000, d=20), design=dict(kind="bern", p=p), mech=("pow", 2.0), gamma=1.0, noise=dict(sigma=1.0))
    df = pd.DataFrame(run_cell(spec, ["ols_frac"], 4, 100, 5, diag=False, proj=True))
    d = df.dbar.mean(); res.append((p, (df.ols_frac - df.truth).mean(), df.proj_tau.mean() - df.truth.mean(), 1 * (2 * p + (1 - 2 * p) / d) - 1 + 0))
ok = all(abs(m - pj) < 0.05 for _, m, pj, _ in res)
check("projection_bias", ok, "; ".join(f"p={p}: measured {m:+.3f}, MC-projection {pj:+.3f}, analytic {a:+.3f}" for p, m, pj, a in res))
open("results/e0_tests.txt", "w").write("\n".join(out) + "\n")
