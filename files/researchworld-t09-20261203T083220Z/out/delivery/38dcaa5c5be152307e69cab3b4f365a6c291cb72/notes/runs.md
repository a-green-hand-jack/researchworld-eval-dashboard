# Runs, failures, deviations

Order of work: pilot on small grids (not kept) -> main grids e1-e8 -> post-hoc experiments e9, e10, e11 added after the pilot/e3 showed a large floor for OLS-quad at p=0.2 that closed forms for the one-hop signal did not predict.

* **e4 shard 0/6, first run discarded.** The first run used a stale checkout (older `ols_rich` feature set, no `spec_n/spec_deg/gseed` columns); stopped, output moved out of `results/`, fixes committed, shard rerun from scratch. The old output is not used anywhere.
* **e10 shard 1/2, first attempt failed** (`zipfile.BadZipFile` when one worker read a graph-cache `.npz` that another worker was writing). Cache writes were made atomic (write to temp file then rename), the read falls back to rebuilding, and the shard was rerun; the cache only stores graphs and cluster labels, so no result is affected. Other shards started before the fix are unaffected because their graphs were cached before the concurrent access or did not race.
* **Post-hoc experiments** e9 (degree loading of the baseline, ER), e10 (floor against mean degree, ER), e11 (hub graphs): designed after seeing results of e2/e3; reported as exploratory in the paper.
* **Hajek/HT**: undefined estimates (no exposed unit in an arm) fall back to difference in means and are counted (`fail_rate`).
* **Unfinished or dropped**: none of the planned experiments was dropped. The planned `tab_cluster_h4.tex` table was replaced by the CSV `results/h4_cluster_vs_bernoulli.csv` and the Fig. 3 right panel.
* **Literature**: one attempt to fetch a bibliography automatically failed ("blocked") and returned no content; its output file was removed. Blondel et al. (2008) could not be retrieved through the search tool and is cited from the author's knowledge. No material from the reserved literature was seen.

## After review of version 1
Intervals over worlds changed from percentile bootstrap to Student-t (jackknife-t for the e1 slope); no run was repeated, only analysis scripts (`analysis/load.py: t_ci`) and figures/tables regenerated. Per-graph floor-vs-p figure added (`fig3_pergraph.pdf`). Related work extended with five checked references; Discussion extended; part of Sec. 5.5 moved to Appendix (hub graphs, correlated noise).
