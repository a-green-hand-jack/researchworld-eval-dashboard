set -e
cd /hutian/repo
python3 scripts/make_results.py results_tables m_effect
python3 analysis/r4.py results results_tables
python3 analysis/verdicts.py results_tables results
python3 analysis/tl_sensitivity.py results results_tables/r1_timelimit_sensitivity.csv
python3 scripts/make_results.py results_tables analysis_meta
python3 analysis/headline.py results_tables results/headline.json
echo REBUILD_DONE
