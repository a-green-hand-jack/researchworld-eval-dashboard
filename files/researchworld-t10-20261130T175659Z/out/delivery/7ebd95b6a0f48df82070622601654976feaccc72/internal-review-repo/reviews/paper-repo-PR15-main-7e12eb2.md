# Review: paper-repo#15 at head 7e12eb2 (main) — approved

Read from `document/main/document.pdf` (built-from 7e12eb29e53b, equal to the PR head); main text ends p. 9, 18 pages with appendices.

Findings of the dcbf514 review:
- N1 fixed: §5.7 now says the studentised bootstrap helps PPI++ (39 to 58%) and not the isotonic estimator (58 to 48%); matches `construction.csv`.
- N2 fixed: §6 now says a monotone calibrator never gains on a U-shape; binned and spline ones do; consistent with §5.3/§5.5.
- N3 fixed: abstract gives the mean ceiling as below 0.6% at N/n = 10 (Table 1(a): 0.52%) and OLS as 10–21% at N/n = 10; quantile 6–32% is stated at N/n = 10 in §5.4.
- n1 ("33 ranked") and n3 (n = 3000 census-income run flagged in the §5.6 setup) fixed; n2 now "5–20%" (computed 5–18%, rounding).
- n4 (Fig. 2/3 small) not blocking.

No new text beyond these edits. Approved.
