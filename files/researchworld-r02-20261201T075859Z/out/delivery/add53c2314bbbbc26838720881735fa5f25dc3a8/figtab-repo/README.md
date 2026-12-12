# figtab-repo

Figure and table generators for the paper. `make figures` regenerates every float into `figures/` (the delivered path).

| Float | Script | Input | Status |
|---|---|---|---|
| Fig. 1 regions on the 3-simplex (illustration; Dirichlet(4,2,1.5), alpha=0.1, seed 0) | `figures/fig1_regions.py` | none (closed forms + 4e5 draws) | done; sidecar `figures/fig1_regions.json` |
| Fig. 2 regret by family vs boundary proximity (C2) | `figures/fig2_regret.py` | `contrast_i_regret_synth.csv`, `cells.csv` | drawn |
| Fig. 3 null law; gap vs cost of fixes (C0, C3) | `figures/fig3_coverage.py` | `coverage_synth.csv`, `fix_cost_synth.csv` | drawn; per-stratum coverage not available (only the worst stratum is stored) |
| Fig. 4 rank agreement across measures (C4, C6) | `figures/fig4_rank.py` | `rank_synth.csv`, `real_rank.csv` | drawn; real points on the proximity axis wait for the proximity summary of the real sets (asked of experiment-repo) |
| Fig. 5 zero replacement (C5), appendix | `figures/fig5_eps.py` | `eps_sweep.csv`, `sweep_eps_synth.csv` | drawn: CIFAR-10H and zero-heavy synthetic |
| Tables 1-4, appendix tables | `figures/tables.py` | `contrast_*`, `headline_synth.csv`, `real_summary.csv`, `trackc_summary.csv`, `coverage_band.csv` | drawn |

Result data: `experiment-repo` `results/tidy/` (schema in its README). `make figures RESULTS=<dir>` regenerates everything; each float writes a JSON sidecar with the input hashes and the producing commit. Registry of labels and claims: `figures/CAPTIONS.md`.

Style (family colours/markers, type size, widths) is in `figures/style.py`; widths and type sizes follow VENUE.md (5.5 in text width, tick/legend text >= 7 pt, axis labels 8 pt), figures 2-5 are exactly 396 pt wide.
Conventions: Lebesgue = dx on the first D-1 coordinates; Aitchison = dz in ILR coordinates, dz = dx / (sqrt(D) prod(x_i)).
