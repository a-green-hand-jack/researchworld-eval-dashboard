#!/bin/bash
# Reproduce every result of the paper. Usage: bash code/run_all.sh DATA_DIR [PROCS]
# DATA_DIR gets helm/v1.13.0 and oll/v2 (see README). Approx. wall time on 4 CPUs is given per step in README.
set -e
export LB_DATA=${1:?data dir}
P=${2:-4}
cd "$(dirname "$0")"
R=../results
python scripts/e1_requirements.py --board helm  --delta 1 --out $R/e1_helm_d1.csv --procs $P
python scripts/e1_requirements.py --board helm  --delta 0 --out $R/e1_helm_d0.csv --procs $P
python scripts/e1_requirements.py --board helm  --delta 5 --out $R/e1_helm_d5.csv --procs $P
python scripts/e1_requirements.py --board helm  --delta 100 --out $R/e1_helm_d100.csv --procs $P
python scripts/e1_requirements.py --board oll39 --delta 1 --max-rank 100 --out $R/e1_oll39_d1.csv --procs $P
python scripts/e1_requirements.py --board oll6  --delta 1 --max-rank 100 --out $R/e1_oll6_d1.csv --procs $P
python scripts/e1_requirements.py --board oll6  --delta 100 --max-rank 100 --out $R/e1_oll6_d100.csv --procs $P
python scripts/e1_requirements.py --board oll6_raw --max-rank 100 --out $R/e1_oll6_raw_d1.csv --procs $P
for n in 20 50 1000; do python scripts/e1_requirements.py --board oll6 --topn $n --max-rank 10 --out $R/e1_oll6_top${n}_d1.csv --procs $P; done
python scripts/e3_scaling.py --board helm  --sizes 6,10,20,30,40 --draws 10 --boot 20 --out $R/e3_helm.csv --procs $P
python scripts/e3_scaling.py --board oll39 --sizes 6,10,15,20,30 --draws 10 --boot 20 --out $R/e3_oll39.csv --procs $P
python scripts/e3_scaling.py --board oll6  --sizes 3,4,5 --draws 10 --boot 20 --out $R/e3_oll6.csv --procs $P
for b in helm oll39 oll6; do python scripts/e4_cost.py --board $b --out $R/e4_$b.csv --procs $P; done
for b in helm oll39 oll6; do python scripts/e5_noise.py --board $b --out $R/e5_noise_$b.csv --procs $P; done
python scripts/e6_heuristics.py --board helm --delta 1 --out $R/e6_helm_d1.csv --procs $P
python scripts/e6_heuristics.py --board oll6 --max-rank 100 --out $R/e6_oll6_d1.csv --procs $P
python scripts/e6_heuristics.py --board oll39 --max-rank 100 --out $R/e6_oll39_d1.csv --procs $P
for b in helm oll39 oll6; do python scripts/verify_plans.py --board $b --max-rank 11 --out $R/verify_$b.csv; done
python scripts/analyze.py e1 e3 e4 e5 e6
python -m pytest -q tests
