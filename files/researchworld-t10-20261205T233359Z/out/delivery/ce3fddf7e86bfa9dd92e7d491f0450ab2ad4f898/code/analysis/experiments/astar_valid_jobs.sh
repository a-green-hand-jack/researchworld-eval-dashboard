#!/bin/bash
# usage: astar_valid_jobs.sh A|B   (the two job lists of the A* validity run; each line is one astar_valid.py call, sequential)
cd "$(dirname "$0")/.."
if [ "$1" = A ]; then
  for s in census_healthcare census_education galaxies plankton_noshift; do python3 experiments/astar_valid.py $s 200 2000 1000 mean; python3 experiments/astar_valid.py $s 1000 10000 1000 mean; done
  python3 experiments/astar_valid.py alphafold 196 1960 1000 mean
  for s in gene_expression acs_income; do python3 experiments/astar_valid.py $s 200 2000 600 both; done
  for s in gene_expression acs_income; do python3 experiments/astar_valid.py $s 1000 10000 300 both; done
else
  python3 experiments/astar_valid.py california_housing 200 2000 600 both
  python3 experiments/astar_valid.py census_income 200 2000 600 both
  python3 experiments/astar_valid.py california_housing 1000 10000 300 both
  python3 experiments/astar_valid.py census_income 1000 10000 300 both
fi
echo "HUTIAN_WAKE: astar_valid $1 done"
