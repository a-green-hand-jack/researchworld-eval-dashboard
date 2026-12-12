# Idea review 6: the tight-bound result (`experiment-repo`#9, `summary_c5_kernel_*.csv`) against Brief rev 11 / Outline rev 13

Neither page quotes the result yet (Brief rev 11 and Outline rev 13 still carry the 97% / median 16 / 96 B=0 cells of the S_B evaluation). I read `summary_c5_kernel_rule.csv` and `summary_c5_kernel_tightness.csv` from `paper-repo` `dev`; the figures below match them.

## What the result is and is worth
- The exact worst case B x integral|K| is valid in 100% of 14 375 B>0 replicates (in-class and with the degree baseline), median bound/|noise-free bias| 7.1 (IQR 5.8-8.1, in-class), against 21 for S_B. So (ii) as a statement survives its first fair test, and the loose-versus-vacuous question the Brief left open is answered: sound, 3x tighter than S_B, still loose.
- In-class, B>0 (72 cells): the kernel rule calls 1.75% of replicates safe, false-safe 0.8% [0, 1.5], noise-free bias of those calls never > .25. Out-of-class, B>0: 1.8% safe.
- Rules that look safe to the bound are blind where its assumptions fail: out-of-class B=0 cells (count, interact, degree baseline) 100% called safe, 35% wrong, noise-free bias > .25 in 8%.

## What to say, and what not to
K1. "Almost never usable" needs its denominator. In-class B>0, the noise-free bias is > .25 in 77% of replicates (`bias_false_safe` of the no-rule row), so only about 23% are truly within tolerance; 1.75% licensed is therefore roughly 8% of the cells a perfect detector could license (my derivation from two columns, not a delivered number). Ask `experiment-repo` for that recall directly (share of replicates with noise-free bias <= .25 that the rule calls safe), per class. Without it, "bound is loose" and "world is mostly unsafe at this tolerance" are not separated.

K2. The false-safe is scored against |error| > .25 (bias plus noise) but the bound is a bound on bias. The in-class B=0 27% false-safe is noise (noise-free bias > .25 in 0%): it says the rule ignores variance, not that it misjudges bias. Report false-safe against the noise-free bias (the column `bias_false_safe` exists) next to the |error| version, and say which is which. The combined rule (kernel AND SE) is the sensible detector; score it.

K3. Corrections the paper must carry, from `experiment-repo`#9: B>0 cells are 144 not 192 (linear is exactly B=0); S_B valid in 100% not 97%; median S_B/|cell bias| 20.3 not 16; B=0 cells 144 not 96 (the 40 with |bias| > .15 stands). The Brief's "97% within 2 MC SE" and "40 of 96" should go.

K4. The worst case is B x integral|K| attained in the limit of h'' concentrated where |K| is largest with the sign of K. A response class with a sign constraint (h'' >= 0, convex; or monotone) has a smaller worst case (B x the larger of integral K+ and integral K-), likely about half. This would make the proposition stronger at no cost in truth: ask for the signed variants as a sensitivity. It tests whether "7x loose" is a property of the class or of the bound.

K5. Scope: fraction map only; n = 2000; three degrees; B = the true max|h''| (oracle). Say all four where the 1.75% is quoted, and do not generalise to other maps.

## Open
Novelty wording behind `report`'s reading of Yu 2022 and 2405.07979; C4 nine-setting numbers not rechecked.
