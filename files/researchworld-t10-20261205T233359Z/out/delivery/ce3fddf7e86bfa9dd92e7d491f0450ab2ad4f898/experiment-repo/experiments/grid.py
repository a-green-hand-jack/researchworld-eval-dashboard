"""Writes the list of cell commands (one per line): `source n N reps what seed rep0`, in priority order (primary cells first).
Real pools: n+N <= 20% of the pool (Outline 5.0). Primary cells: N = 10 n, n in {200, 1000} where the cap allows."""
CH = 250  # reps per chunk (chunks use disjoint rep indices -> identical to one long run)
cells = {}  # (source, n, N, what) -> reps
order = []
def add(src, ns, Ns, reps, what):
    for n in ns:
        for N in Ns:
            k = (src, n, N, what)
            if k not in cells:
                order.append(k)
            cells[k] = max(cells.get(k, 0), reps)
# --- primary cells
for s in ("gene_expression", "census_income", "acs_income"):
    add(s, [200], [2000], 2000, "both"); add(s, [1000], [10000], 2000, "both")
add("california_housing", [200], [2000], 2000, "both")
for s in ("census_healthcare", "census_education", "plankton_noshift"):
    add(s, [200], [2000], 5000, "mean"); add(s, [1000], [10000], 5000, "mean")
add("galaxies", [200], [2000], 5000, "mean"); add("alphafold", [196], [1960], 5000, "mean")
# --- synthetic cells with exact truth (validity + theory), all arms
for s in ("synth_lin", "synth_lin_het", "synth_tanh", "synth_sq", "synth_step_t5", "synth_lin_het2"):
    add(s, [50, 100, 300, 1000, 3000], [5000], 1000, "both")
for s in ("synth_tanh", "synth_lin_het"):
    add(s, [300], [30, 100, 300, 1000, 20000], 1000, "both")
for nz in ("0.3", "0.5", "1.0", "2.0"):
    add(f"synthq_tanh_{nz}", [300], [5000], 1000, "both")
# --- real continuous-Y pools: n sweep (E6), N sweep at n=1000 (E4), 1000 reps
add("gene_expression", [50, 100, 300, 1000, 3000], [5000], 1000, "both"); add("gene_expression", [1000], [250, 1000], 1000, "both")
for s in ("census_income", "acs_income"):
    add(s, [50, 100, 300, 1000, 3000], [10000], 1000, "both"); add(s, [1000], [250, 1000], 1000, "both")
add("california_housing", [100, 300, 1000], [2000], 1000, "both"); add("california_housing", [300], [100, 500], 1000, "both")
# --- mean only: all supplied sets, n sweep (cheap)
add("galaxies", [100, 300, 1000], [2000], 5000, "mean"); add("alphafold", [100, 300], [1500], 5000, "mean")
add("forest", [30, 50], [250], 5000, "mean"); add("ballots", [30, 50], [150], 5000, "mean")  # exploratory: the 20% cap leaves n < 60
for s in ("census_healthcare", "census_education", "plankton_noshift", "plankton_shift"):
    add(s, [100, 200, 300, 1000, 3000], [10000], 5000, "mean"); add(s, [200], [2000], 5000, "mean"); add(s, [1000], [250, 1000, 10000], 5000, "mean")
for src, n, N, what in order:
    reps = cells[(src, n, N, what)]
    ch = CH if what == "both" else 1000
    for r0 in range(0, reps, ch):
        print(src, n, N, min(ch, reps - r0), what, 0, r0)
