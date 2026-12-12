"""Fix, from the development benchmarks only, the choices the confirmatory contrasts depend on; writes results/freeze.json and
docs/FREEZE.md. Run after the development cubes and before any confirmation cube is summarised.
python3 code/scripts/freeze.py --dev results/cells_dev.csv   (cells table of the development benchmarks, from build_results.py --benchmarks <dev>)"""
import argparse, json, subprocess, sys, time
import numpy as np, pandas as pd
from fewitems.data import SIM_Q, SIM_CAP
import os as _os; sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), ".."))
from fewitems import pool as P

ap = argparse.ArgumentParser(); ap.add_argument("--dev", required=True); ap.add_argument("--out", default="results/freeze.json")
a = ap.parse_args()
cells = pd.read_csv(a.dev)
assert set(cells.role) == {"dev"}, "freeze must be computed from development benchmarks only"
ours, pub = P.dev_selection(cells)
d = cells[cells.n_over_N.isin(P.PRIMARY) & cells.regime.isin(P.SELECTION_REGIMES)]
tab = d.groupby(["method", "regime"]).lr_mae.mean().unstack().assign(score=lambda x: x.mean(1)).sort_values("score")
rev = subprocess.check_output(["git", "rev-parse", "HEAD"]).decode().strip()
fz = dict(ours=ours.index[0], published=pub.index[0], ours_scores=ours.round(4).to_dict(), published_scores=pub.round(4).to_dict(),
          gap_rule="pairs of targets (same split) with true gap > gap_z*sqrt(2)*SE_SRS(n at 5% of N; p = mean source accuracy); gap_z = 1.0",
          gap_z=1.0, primary_n_over_N=P.PRIMARY, min_effective_targets=P.MIN_FAMILIES,
          dev_benchmarks=sorted(cells.benchmark.unique().tolist()), frozen_at_code_revision=rev, frozen_on=time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()))
json.dump(fz, open(a.out, "w"), indent=1)
open("docs/FREEZE.md", "w").write(f"""# Freeze (written before any confirmation cube was summarised)

Code revision at freeze: `{rev}`. Development benchmarks: {', '.join(fz['dev_benchmarks'])}.
Everything else in the study (all designs x estimators x budgets) is run for every benchmark; the choices below only select which
rows enter the confirmatory contrasts, and they are made from the development benchmarks alone.

## Selection rule (fixed in `docs/DESIGN.md` before the dev run)
Score of a method = mean over regimes (random, extrapolation, similarity), primary budgets n/N in {{2,5,10}}% and development benchmarks
of the log ratio MAE(method)/MAE(n random items, plain mean); lower is better. Regimes in the score: random, extrapolation,
similarity-held-out (the name-based family rule is a 4-benchmark check and is not used for selection). Ties within 0.005 are resolved by the order of the sorted table (no further rule).
- **ours** = best member of the lambda family (designs random/strat/latent/uneq x estimators irt0 (lambda=0), pirt (n/N), diff_cf (1),
  irt_lamhat (lambda chosen on sources)): `{fz['ours']}`.
- **best published baseline** = best of the four re-implementations (anchor/mean = Anchor Points, anchor/pirt = tinyBenchmarks-style,
  info/irt0 = metabench-style, random/ridge = assessor-style): `{fz['published']}`; chosen once, globally.

Scores (log MAE ratio, mean over regimes/budgets/dev benchmarks):
{ours.round(3).to_string()}

{pub.round(3).to_string()}

By regime, all methods (primary budgets):
{tab.round(3).head(25).to_string()}

## Other frozen rules
- Contrast (iii): pairs of targets in the same split with true gap > {fz['gap_z']} x sqrt(2) x SE_SRS(n at 5% of N); p = mean source accuracy.
- Pooling: DerSimonian-Laird random effects over benchmarks of the per-benchmark log MAE ratio; within-benchmark variance from the
  bootstrap over target families x subset draws; one-sided upper 95% bound = estimate + 1.645 SE.
- A pooled cell is `inconclusive` when its effective independent targets (sum over benchmarks of target families) < {P.MIN_FAMILIES} or fewer than 4 benchmarks.
- Draws: random/strat/latent/uneq 10 per split (40 in the extrapolation split), anchor 3, info 1.
- Similarity-held-out rule: kappa-quantile q = {SIM_Q}, largest group <= {SIM_CAP} of the models, average linkage on 1 - kappa, 5 balanced folds; fixed in `fewitems/data.py` at this revision.
- Internal sanity check of the re-implemented published methods: `results/sanity_published.csv` (random regime, n = 100, development benchmarks).
""")
print(open("docs/FREEZE.md").read())
