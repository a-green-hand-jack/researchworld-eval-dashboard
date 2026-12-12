"""Per-stage compute table for results/README.md "Compute".
Reads results/compute_timing_log.csv (rows written by run/timed.py: stage, label, rc, wall_s, cpu_s, maxrss_mb; from
run/timing_campaign.sh) and results/compute_by_cell.csv (recorded explainer seconds of stages 1 and 2, from
run/compute_report.py). Writes results/compute_by_stage.csv and prints it.
longest_job_h = CPU hours of the longest single job (CPU seconds of the re-timed job; recorded for stages 1-2, 4 German MLP).
Scalings (stated in the README): seed floor = measured block x (20 / seeds in the block); German MLP seed floor = one seed x 20;
German MLP background study is not re-timed (original job record, passed as argument, hours); stages 1 and 2 are recorded sums.
usage: python3 run/compute_summary.py ../results GERMAN_MLP_BGSTUDY_HOURS PILOT_HOURS"""
import sys, os
import pandas as pd

res, mlp_bg_h, pilot_h = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
t = pd.read_csv(os.path.join(res, "compute_timing_log.csv"))
assert (t.rc == 0).all(), t[t.rc != 0]
c = pd.read_csv(os.path.join(res, "compute_by_cell.csv"))
h = lambda s: s / 3600.0


def agg(sub, scale=None):
    sc = sub.label.map(scale) if scale is not None else 1.0
    return dict(n_jobs=len(sub), cpu_h=h((sub.cpu_s * sc).sum()), longest_job_h=h(sub.cpu_s.max()),
                peak_mb=sub.maxrss_mb.max())


rows = []
def add(stage, what, d, how):
    rows.append(dict(stage=stage, what=what, **d, how=how))

g = c[c.stage == "grid"]; lim = c[c.stage == "phi_lim"]
add("1", "repeat-run grid (21 cells, F and R)",
    dict(n_jobs=int(g.n_chunks.sum()), cpu_h=g.cpu_hours_excl_stalls.sum(), longest_job_h=g.max_chunk_hours.max(), peak_mb=t[t.stage == "gridprobe"].maxrss_mb.max()),
    f"recorded per-run seconds summed, {int(g.n_stalls.sum())} stalled calls removed (raw sum {g.cpu_hours.sum():.2f} h); n_jobs = result chunks; longest = slowest chunk without its stall; peak memory from a re-run chunk")
p = t[t.stage == "prep"]
add("0", "prepare cells (22 cells incl. Arrhythmia RF)", agg(p), "re-timed, full run per cell; CPU seconds")
add("2", "phi_lim (d > 10 cells)", dict(n_jobs=int(lim.n_chunks.sum()), cpu_h=lim.cpu_hours.sum(), longest_job_h=lim.max_chunk_hours.max(),
    peak_mb=t[t.stage == "philim-probe"].maxrss_mb.max()), "recorded per-run seconds summed; peak memory from a 1-instance re-run of three cells")
v = t[t.stage.str.startswith("validate")]
add("3", "reference validation (core, enum20, German MLP converged re-run)", agg(v), "re-timed, full run per job")
b = t[t.stage == "bgstudy"]
d = agg(b); d["cpu_h"] += mlp_bg_h; d["longest_job_h"] = max(d["longest_job_h"], mlp_bg_h)
add("4", "background study (German, GMSC x 4 models)", d, f"re-timed, 7 jobs; German MLP {mlp_bg_h:g} h from its job record (merged parts)")
s = t[t.stage == "seedfloor"]
sc = {l: (20.0 if l.endswith("seed1") else 4.0) for l in s.label}
for l in s.label:
    if l.startswith("german-lr"): sc[l] = 2.0   # two measured blocks of 5 seeds: 4 blocks = mean x 4 -> each counts 2
d = agg(s, sc)
d["longest_job_h"] = h((s.cpu_s * s.label.map(lambda l: 5.0 if l.endswith("seed1") else 1.0)).max())  # delivered jobs: 5 seeds per job
add("5", "retrain-seed floor (20 seeds, 16 cells; German LR measured as two blocks)", d, "one 5-seed block per cell x 4 (German LR: two blocks x 2; German MLP: one seed x 20); longest = one 5-seed job")
a = t[t.stage == "analysis"]
add("4b,6-11", "analysis scripts", agg(a), "re-timed, one pass")
o = t[t.stage == "ownbg"]
add("10", "own-background protocol R (15 cells, no German MLP, x 2 explainers)", agg(o), "re-timed, full run per job")
d = pd.DataFrame(rows)
tot = d.cpu_h.sum() + pilot_h
d.loc[len(d)] = dict(stage="pilot", what="pilot runs (recorded seconds)", n_jobs=0, cpu_h=pilot_h, longest_job_h=0, peak_mb=0, how="recorded per-run seconds of the pilot")
d.loc[len(d)] = dict(stage="total", what="project (without lost and repeated runs, which were not recorded)", n_jobs=int(d.n_jobs.sum()), cpu_h=tot,
                     longest_job_h=d.longest_job_h.max(), peak_mb=d.peak_mb.max(), how="sum")
d = d.round({"cpu_h": 2, "longest_job_h": 2, "peak_mb": 0})
d.to_csv(os.path.join(res, "compute_by_stage.csv"), index=False)
print(d.drop(columns="how").to_string(index=False))
