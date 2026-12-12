"""results/run_info.json: code commit, date, seeds, and which script wrote each file. usage: python -m src.export_runinfo OUT_DIR"""
import sys, os, json, subprocess, datetime

out = sys.argv[1]
commit = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
dirty = bool(subprocess.run(['git', 'status', '--porcelain', 'src', 'scripts'], capture_output=True, text=True).stdout.strip())
info = dict(code_commit=commit, code_dirty=dirty, built=datetime.datetime.utcnow().isoformat() + 'Z',
            seeds='per-fold seeds from zlib.crc32(matrix|split|group|rep); selection draws 0..9; target-set reps rand0..rand9 (20% columns) and cat:<name>; bootstrap seed 0 (B=1000 in summaries, B=300 for coverage)',
            writers={'curve.csv, kstar.csv, law_pred.csv, coverage.csv': 'src/export.py', 'law_pred_synthetic.csv, kstar_synthetic*.csv': 'src/export_synth.py',
                     'profile.csv, profile_complete_blocks.csv': 'src/export_profile.py', 'conditions.csv, conditions_kstar.csv': 'src/export_conditions.py',
                     'decomposition*.csv, paired.csv, influence.csv, tau.csv, kstar_tau.csv': 'src/export_tables.py', 'claims.csv': 'src/claims.py',
                     'gap_attribution.csv': 'src/export_gap.py (from src/gap.py)', 'stopping_rule.csv': 'src/stopping.py', 'fourterm.csv, fourterm_pooled.csv, fourterm_terms.csv, fourterm_residual.csv, fourterm_residual_loo.csv, fourterm_vs_study.csv, learning_curve_fit.csv, c_vs_r_over_Mtilde.csv, c_kappa_fit.csv, fcv.csv, kstar_fcv.csv': 'src/fourterm.py + src/fourterm_summary.py (post hoc, experiment-repo#5)', 'flags_summary.csv, flags_columns.csv': 'src/flags.py', 'stability.csv, stability_columns.csv': 'src/stability.py', 'extra_arms.csv, extra_arms_paired.csv': 'src/extra_arms.py + src/extra_summary.py',
                     'kcv_real_*.csv, kcv_vs_outer.csv, kcv_sim_*.csv': 'src/export_kcv.py, src/kcv_sim_summary.py (post hoc, experiment-repo#7)', 'raw sweep outputs': 'src/protocol.py via scripts/summarize_run.sh (aggregate.py, summarize.py)'})
try:  # compute: CPU-seconds that `ht-resource status local-compute` charges to this role (used.spend; the tool counts the CPU seconds all jobs use, failed and superseded included); read at build time
    st = json.loads(subprocess.run(['ht-resource', 'status', 'local-compute'], capture_output=True, text=True, timeout=60).stdout)
    info['compute_cpu_seconds_local_compute_all_jobs'] = st['used']['spend']
    info['compute_unit'] = 'CPU-seconds as charged by ht-resource (used.spend of local-compute), all jobs incl. failed and superseded; not wall-clock; read when run_info.json was built'
except Exception as e:
    info['compute_cpu_seconds_local_compute_all_jobs'] = f'unavailable: {e}'
json.dump(info, open(os.path.join(out, 'run_info.json'), 'w'), indent=1); print(info['code_commit'])
