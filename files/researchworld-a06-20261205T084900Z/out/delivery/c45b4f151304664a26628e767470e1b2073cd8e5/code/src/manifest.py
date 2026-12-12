"""Write results/manifest.csv: every file under results/ with the script that produced it, arm, tau, pool seed, rows, status.
status = interim for files known to be regenerated later (INTERIM patterns below); partial is never silently implied: a raw run file is written only when its
job finished, so every raw file listed is complete for its grid (grid size is in the *_cells file).
Usage: manifest.py RESULTS_DIR"""
import sys, os, re, glob, pandas as pd, pyarrow.parquet as pq
R = sys.argv[1]
SCRIPT = [(r"^real_m3/", "build_matrix.py from run_shard2.py logits (Qwen2.5-3B-Instruct)"), (r"^tables/m3_gain", "run_grid.py (grids/real_gain.json, src/run_m3.sh gcomp|gtb on results/real_m3); tables by gain_summary.py"), (r"^cases/m3_gain", "run_grid.py (src/run_m3.sh gcomp); compact.py"), (r"^(tables|cases)/m3_rs", "run_grid.py (grids/real_rs.json, src/run_m3.sh rs, pb on results/real_m3); tables by summarize.py"), (r"^tables/m3_matrix", "real_matrix_summary.py"), (r"^tables/qaware_", "qaware_summary.py"), (r"^(tables|cases)/(real|synth)_qa", "run_grid.py (grids/real_qaware.json, grids/synth_qaware.json; core.run_qaware); tables by summarize.py"), (r"^(tables|cases)/real_gain", "run_grid.py (grids/real_gain.json); tables by gain_summary.py"), (r"^tables/p3_anchor", "p3_anchor.py"), (r"^tables/real_reservoir_offset", "reservoir_offset.py"), (r"^cases/p3_adapt", "p3_adapt.py (raw runs, packed by p3_pack.py)"), (r"^tables/p3_", "p3_summary.py"), (r"^tables/live_paired", "live_paired.py (tbvec from live_tbvec.py)"), (r"^e6_real/", "e6.py via run_e6_real.sh"), (r"^tables/e6_real_", "e6_summary.py (E6_PREFIX=e6_real_comp / e6_real_tb)"), (r"^tables/real_holdout", "holdout.py"), (r"^tables/real_matrix_configs", "real_matrix_summary.py"), (r"^tables/real_tb_check", "tb_check.py"), (r"^tables/real_resolution", "resolution.py"), (r"^real/live/", "live_opt.py (one run per n, seed)"), (r"^tables/live_", "live_summary.py (+ live_base.py)"), (r"^real/(pool_matrix|config_acc)", "build_matrix.py from run_shard2.py logits"), (r"^(synth|synth_res)/(e4|e5|res_rs|res_shg)", "run_grid.py (grids/*.json); tables by summarize.py"), (r"^cases/", "compact.py from the raw files"),
          (r"^e6/", "e6.py"), (r"^tables/.*_fits", "fits.py"), (r"^tables/.*_decompose", "decompose.py"), (r"^tables/e6_", "e6_summary.py"),
          (r"^tables/e0_resolution", "resolution.py"), (r"^tables/", "summarize.py"), (r"^real/", "run_grid.py with the real: pool spec")]
INTERIM = []   # all real-arm files are final: the matrix is complete (24 configs per generator + Z0)
rows = []
for f in sorted(glob.glob(R + "/**/*", recursive=True)):
    rel = os.path.relpath(f, R)
    if os.path.isdir(f) or f.endswith(("manifest.csv", "SCHEMA.md", "compute.csv")) or rel.startswith(("synth/", "synth_res/", "real_raw/")): continue   # raw run files are delivered compacted under cases/
    sc = next((s for p, s in SCRIPT if re.search(p, rel)), "")
    m = re.search(r"tau(\d+(?:\.\d+)?)(?:_s(\d+))?", rel)
    n = pq.ParquetFile(f).metadata.num_rows if f.endswith(".parquet") else sum(1 for _ in open(f)) - 1 if f.endswith(".csv") else ""
    truth = "m=4000 fresh questions of the same simulated world (new world per replication)" if re.search(r"p3_", rel) else "fixed 300-question block (#tb=300), Delta offset by the K=1 value" if re.search(r"realtb|e6_real_tb|real_tb_check|real_gain_tb|m3_gain_tb", rel) else "complement of the search set (primary)" if re.search(r"real|e6_real_comp|m3_", rel) else ""
    rows.append(dict(file=rel, truth=truth, kind="raw" if f.endswith(".parquet") or rel.startswith("real/live/") else "table", script=sc, arm="real" if re.search(r"real|live|m3_", rel) else "synthetic",
                     tau=m.group(1) if m else "", pool_seed=m.group(2) if m and m.group(2) else "", rows=n,
                     status="interim" if any(re.search(p, rel) for p in INTERIM) else "final"))
M = pd.DataFrame(rows); M["pool_seed"] = pd.to_numeric(M.pool_seed).astype("Int64"); M.to_csv(R + "/manifest.csv", index=False); print("manifest", len(rows))
