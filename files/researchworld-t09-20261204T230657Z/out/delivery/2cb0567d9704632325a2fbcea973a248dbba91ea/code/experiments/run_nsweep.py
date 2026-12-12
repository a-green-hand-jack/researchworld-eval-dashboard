"""n x mean-degree grid on ER (d and n varied independently): variance law and projection bias at fixed d, varying n,
and at fixed d/n. Bernoulli(0.5), sigma=1."""
import sys, time, warnings
sys.path.insert(0, ".")
warnings.filterwarnings("ignore")
from experiments.common import *  # noqa

rows, raw = [], {}
t0 = time.time()
for n in (1000, 2000, 4000, 8000):
    for d in (10, 40, 160):
        A = graphs.make("er", n=n, mean_deg=d, seed=1)
        for mn, kw, tag in (("linear", dict(gate=0.0, tau=0.0), "nsweep_null"), ("sat", dict(beta_deg=0.0), "nsweep_main"), ("thresh75", dict(beta_deg=0.0), "nsweep_main")):
            r, w = run_cell("er", A, 1, mn, kw, 0.5, 1.0, 1000, ("frac", "count", "frac_quad"), tag, extra=("dm",), meta=dict(n_req=n, d_req=d))
            rows += r; raw.update(w)
        print(n, d, f"{time.time()-t0:.0f}s", flush=True)
save(rows, raw, "nsweep_er")
