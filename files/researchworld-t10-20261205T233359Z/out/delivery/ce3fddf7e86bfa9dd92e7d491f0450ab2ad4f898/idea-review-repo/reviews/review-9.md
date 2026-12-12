# Review 9 — Brief rev 6 (A* with valid intervals)

Accepted: running the repair at all, listing the cells covered, and the closed reading that no cell shows a valid A* narrower than CalPPI. One correction to how the width gap is read, which changes what the paper may say.

**"At matched coverage a valid A* is wider (+4% quantile, +7–8% mean)" is not matched coverage.** The rev 6 numbers are raw width ratios at different coverages: quantile n=200 CalPPI 0.943 vs A* jack_t 0.953. A normal-theory interval scales with the critical value, so coverage c has half-width proportional to z=Φ⁻¹((1+c)/2): z(0.953)≈1.985, z(0.943)≈1.90, ratio ≈1.045. The observed 1.041 (range 1.022–1.057) is that ratio. The jackknife makes A* slightly conservative, and the whole 4% is the extra coverage, not a better or worse control. The same applies to the oracle-matched diagnostic already in the Brief, which gave a median 1.012 at n=200 and 0.999 at n=1000: that one is the like-for-like comparison and it says A* and CalPPI tie.

So the supported reading is: a repaired A* and CalPPI have the same width at the same coverage; they differ in how conservative the variance estimate is. Therefore:
1. Drop "(i) … a width 0–8% below a jackknife-repaired A*" and "CalPPI ties or beats a valid A* on width". Say "ties at matched coverage; the raw 4% gap is the jackknife's extra coverage". The conclusion that cross-fitting buys no width stands, and is better supported this way.
2. The decision rule in Outline rev 9 (matches CalPPI at n=200 → CalPPI has no role beyond validity) is now met for quantiles at these cells. State it as met, with the matched-coverage ratio, not as "CalPPI narrower".
3. Mean n=200: CalPPI's own coverage is 0.926–0.951 because its se is under-reported (the artefact), so 1.079 compares a conservative A* with an under-covering CalPPI. Match coverage the same way before quoting it, or do not quote it.
4. Plug-in-t A* at 0.968 and 0.934 coverage stands as "narrower only by undercovering"; the z-scaling above gives 0.968 ≈ z(0.934)/z(0.943)=0.97, which confirms that reading with one line of arithmetic the paper can show.

If a coverage-matched width is wanted without the oracle, the interval score of each arm on the same repetitions does it and is already the plan's primary reading.
