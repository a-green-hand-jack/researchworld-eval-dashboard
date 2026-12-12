"""Control for H1, H2, H3, H4 against the zero floor delta_z (sound-analysis section 4; DESIGN addendum C.1 / section 8).
For each delta_z in {1e-6, 1e-4, 1e-3, 1e-2} the 16 K = 3 cells of results/tidy_c5 at n_cal = 500, replications 0-99 (delta_z = 1e-3: the main run restricted to
the same cells and replications) go through the unchanged scripts h1_pit.py, contrasts.py (regime contrasts, reversals, interaction slopes) and h4_gap.py.
The outputs of every delta_z are kept in OUT/dz<value>/ and summarised in OUT/summary.csv: per delta_z, the number of rejected H1 tests (Holm), the H2 interaction
per generator, the share of defined regime-contrasts with a measure reversal, and the number of regimes in which the H4 contrasts exclude 0 on the positive side.
Only the lambda = 0 score depends on delta_z, so only the contrasts that involve it (A and the H4 rows of lambda = 0) can change; the rest is recomputed as a check.
usage: python3 code/analysis/c5_retest.py results/tidy_c5 results/tidy results/c5_retest"""
import sys, os, subprocess, tempfile
import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
tc5, tmain, out = sys.argv[1:4]
FLOORS = (1e-6, 1e-4, 1e-3, 1e-2)
rows = []
for fl in FLOORS:
    od = os.path.join(out, f"dz{fl:g}"); os.makedirs(od, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for nm in ("cases", "volume", "slabs"):
            if fl == 1e-3:
                d = pd.read_parquet(os.path.join(tmain, nm + ".parquet")); d = d[(d.n_cal == 500) & (d.rep < 100)]
            else:
                d = pd.read_parquet(os.path.join(tc5, nm + ".parquet")); d = d[d.zero_floor == fl]
            assert d.rep.nunique() == 100 and d.regime.nunique() == 16, (fl, nm)
            d.to_parquet(os.path.join(tmp, nm + ".parquet"))
        run = lambda *a: subprocess.run(["python3", "-W", "ignore", *a], check=True, capture_output=True)
        run(os.path.join(here, "h1_pit.py"), os.path.join(tmp, "cases.parquet"), os.path.join(od, "h1_pit_tests.csv"))
        run(os.path.join(here, "contrasts.py"), os.path.join(tmp, "volume.parquet"), od)
        run(os.path.join(here, "h4_gap.py"), os.path.join(tmp, "slabs.parquet"), od)
        for f in ("worst_slab_gap.parquet", "h4_gap_rate.csv"): os.remove(os.path.join(od, f))   # per-replication gaps and the n_cal-rate need three n_cal: not delivered, size of the code ZIP
    print("done", fl, flush=True)
