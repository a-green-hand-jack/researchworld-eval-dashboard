# figtab-repo

Figures and tables of the paper, delivered to `paper-repo` (`figures/`, `tables/`).  `figs/make_all.sh EXPERIMENT_REPO_DIR` regenerates all of them from experiment-repo's `results/` (matplotlib, pandas, numpy; fonts STIX, embedded, no Type 3).  Each output has a `.json` beside it with the plotted numbers, the experiment-repo commit and sha256 of the input files.  Matching sizes: figures are drawn at <= 5.5 in wide with 7 pt as the smallest type; include with `width=\linewidth` (scales up by at most 18%, never down).

| Output | Claim carried | Generator | Input |
|---|---|---|---|
| `tables/tab_datasets_winners.tex` | The rule changes who is first (E1) | `figs/tab_datasets_winners.py` | `data/processed/*`, `code/core.py` ranking |
| `figures/fig_frontier.pdf` | Cost-to-first frontier: breadth is a feasibility threshold, then cost is flat under linear cost (E2) | `figs/fig_frontier.py` | `results/main_*_100.csv`, `frontier_*_100.csv` |
| `figures/fig_dist.pdf` | Min breadth and depth over 30 targets per rule, IQR and bootstrap CI; HELM at ceiling 100 and best observed, OLB at 100 (E3) | `figs/fig_dist.py` | `results/main_*_{100,best}.csv` |
| `tables/tab_cost_breadth.tex` | The medians and CIs of Fig. 2 (ceiling 100) as numbers, 8 rules | `figs/tab_cost_breadth.py` | same, `summary/paired_rules.csv` |
| `figures/fig_scaling.pdf` | Min breadth and cost against m on random HELM task subsets vs floor(m/2)+1 (E5) | `figs/fig_scaling.py` | `results/scaling_helm.csv` |
| `figures/fig_sensitivity.pdf` | Rule order across ceilings/cost models; winner stability under noise; feasibility under realistic ceilings (E4/E6/E7) | `figs/fig_sensitivity.py` | `results/summary/paired_rules.csv`, `noise_winner.csv` |

Target set of Figs 1-2, Table 2: the 30 models at positions 2..31 of the mean ranking, the same for every rule (a model already first under a rule has cost 0 and counts).  Figure 1 and 2 default to ceiling 100; `fig_frontier.py EXP OUT all 100` / `... best` and `fig_dist.py` take rule set and ceiling arguments for the appendix variants.
