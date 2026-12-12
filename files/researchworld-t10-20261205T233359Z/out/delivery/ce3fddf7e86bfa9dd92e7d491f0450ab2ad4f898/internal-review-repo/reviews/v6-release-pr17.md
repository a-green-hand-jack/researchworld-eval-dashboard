# Review: paper-repo#17, Release v6 (main into release), head 9ba7a58, built-from 9ba7a5824fa0

Verdict: approved. No open `must`.

Read from the system-built `main/document.pdf` (22 pages; body ends p. 8, References p. 9, AI Use and Impact statements present), then checked against results/ and the code README.

Checked against results (recomputed):
- floor vs simulation: 790 pairs (733 quantile, 57 mean), 310 on real sets, corr 0.98, median excess 0.006, max 0.21; corr 0.91 over all 790.
- E11: 777 cells, 14 sources, corr 0.96 overall, 0.98 on the 293 real cells; MAE from one draw 0.031 vs 0.088 for "no gap".
- A* jackknife (astar_valid.csv): mean n=200 coverage 94.8% vs CalPPI 93.3%, width ratio 1.079 (1.044-1.131); n=1000 96.0 vs 95.6, 1.016; quantiles n=200 95.3 vs 94.3 at 1.041 (1.022-1.057); n=1000 95.3 vs 95.3 at 1.009. Matches Appendix G, abstract and Table 1.
- 69 of 74 mean cells with CalPPI sd above PPI++ (real pools incl. plankton shift), five exceptions 0.9983-0.9999; se/sd 0.91-1.00 vs 0.95-1.01.
- Unclipped mean gap (e2_floor_unclipped.csv) unchanged from the v4 check.
- Grid totals (543 chunks, 118 settings, 22 sources, 297,000 repetitions, 36.7 h) agree between Appendix I and code/README.md.

May findings (not blocking): §5.3-§5.6 and Appendix G are dense and use many numbers per paragraph; the Table 1 A*J ratio columns are read against coverage that is not equal, which the caption says.
