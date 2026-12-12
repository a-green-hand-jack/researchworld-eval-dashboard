# tab1_coverage — facts for the caption (delivered; the caption is embedded in paper/tables/tab1_coverage.tex)
Claim (Outline, Table 1): whether the intervals reach nominal coverage over the primary cells, arm by arm.
Placement: single column (table, 3.25 in), \small, booktabs, caption above.
Shown: over the primary cells (mean: 15 cells; quantile: 19 cell-level pairs), per arm the count with Wilson upper bound < 0.95, and the lowest and highest coverage. All quantile arms use the primary interval rule. PPI++ (package) is not run at quantiles.
Facts: mean: classical 3/15 undercover, PPI 3/15, PPI++ (pkg) 4/15, PPI++ 3/15, A* 7/15 (min 89.2), CalPPI 6/15 (min 90.2). Quantile: classical 1/19, PPI 0/19, PPI++ 0/19, A* 10/19 (min 92.8), CalPPI 2/19 (min 93.8).
The failing CalPPI cells are listed in paper/tables/tab1_coverage_failing_cells.txt (7 cells). Most are the heavy-tailed income sets at n=200 (ACS income 90.2%, census income 90.8%), where every arm incl. classical is below nominal; the others are census education 93.5, plankton 92.6, AlphaFold 94.3, ACS income n=1000 94.0 and two ACS income quantile levels (93.8).
