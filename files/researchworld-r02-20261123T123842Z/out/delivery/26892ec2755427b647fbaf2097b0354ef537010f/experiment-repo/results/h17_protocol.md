# H17 protocol, recorded before any outcome was computed (2026-11-23)

**Source.** github.com/tonmcg/US_County_Level_Election_Results_08-20, files `2016_US_County_Level_Presidential_Results.csv` and
`2020_US_County_Level_Presidential_Results.csv` (fetched 2026-11-23 from raw.githubusercontent.com through the research network; local copies in
`/hutian/data/county/2016.csv`, `2020.csv`, not redistributed here). Repository licence: MIT (the data are public election returns). The README
states the files are for academic research and analysis and are "not authoritative"; 2016 was scraped from Townhall.com, 2020 from Fox News, Politico and the
New York Times. Annotator-free: the data are aggregated returns, not human-subject data.

**Cleaning rule (fixed before outcomes).**
1. Join the two years on the 5-digit county FIPS (2016 `combined_fips`, zero-padded; 2020 `county_fips`).
2. Alaska is excluded entirely: the 2016 file has 29 rows with the same Alaska-wide total (repeated) under distinct codes, the 2020 file has 40 state house districts
   (codes 029xx); there is no common unit.
3. One recode, from public Census documentation and not from outcomes: Oglala County SD, FIPS 46113 (2016) became Oglala Lakota County, FIPS 46102 (2020).
4. No other row is dropped: the remaining 3111 + 1 = 3112 units match one-to-one (DC kept, as a county equivalent, in the South). No row has D + R > total.
5. other = total - D - R in each year; 2 counties have other = 0 exactly in 2020 (exact zero in the target; handled by the delta-replacement of the
   Aitchison score, delta = 1e-4, as in every other analysis).

**Task.** y = 2020 composition (D, R, other) / total; features x = (ilr1, ilr2) of the 2016 composition and log 2016 total votes
(ilr1 = ln(D/R)/sqrt2, ilr2 = sqrt(2/3) ln(sqrt(D R)/other)). 40 random splits (seed 17_000_000 + split): fit 1000 / diagnostic 600 / calibration 600 / test = 912.
Predictor: SoftmaxReg(degree 2, cross-entropy) on x (the synthetic-study predictor, fitted on the fit split).
sigma-hat: poly = ridge degree 3 on x, gb = HistGradientBoostingRegressor(max_iter 100, learning_rate .1, max_depth 3, min_samples_leaf 40, no early stopping,
random_state 0) on the raw x; both fitted on the squared Euclid residual norm of the diagnostic split (floor 1% of its mean).
Unseen slices: census regions (4; Northeast, Midwest, South, West by state, DC in the South), min-component quintiles, entropy terciles (the latter two from
the calibration p-hat); argmax class bins and vote-size terciles (visible, log total votes) reported beside them. exc_unseen = max over
(region, min, ent) of [gap_family - exact-null median gap_family] (null: coverage independent of the slice, c ~ Beta(k, n_cal+1-k), 100 draws).
**Premise** (checked first): mean over splits of exc_family for euclid.none >= 0.03 for at least one of region, min, ent; the per-slice mean |coverage - 0.9| is reported as well.
**H17**: for Mondrian-sigma-hat-gb (terciles, Euclid) minus unnormalised Euclid, and minus the sigma-hat-gb rescaled score, mean over splits of the exc_unseen difference <= -0.01
with the 95% interval excluding 0, by both the t interval over the 40 splits and the conservative paired-county-bootstrap interval (mean +- 1.96 mean within-split
bootstrap SD, 100 paired county-level weight draws per split); and hel / ait / pw (gamma-hat) unnormalised not better than Euclid unnormalised by 0.01.
Everything else (poly sigma-hat, quintiles, Hellinger-Mondrian, Mondrian on ||p-hat|| and on vote size) is reported as sensitivity/exploratory.

**Disclosure.** Before this file was committed a 2-split smoke test of `experiments/e17_county.py` was run and its first lines inspected (split 0 and 1
of the 40; nothing was changed after seeing them). The full 40 splits (seeds 17_000_000 + 0..39, which include those two) are the analysis.
