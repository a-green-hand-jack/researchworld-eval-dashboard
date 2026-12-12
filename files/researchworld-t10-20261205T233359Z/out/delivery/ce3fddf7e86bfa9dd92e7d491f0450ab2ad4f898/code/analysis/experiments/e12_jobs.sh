#!/bin/bash
# E12 semi-synthetic simulation list (n=200, N=2000): mean 1000 reps (cube, logistic; logit for probability scores), quantile levels 0.25/0.75 500 reps (cube_s, logistic_s)
cd "$(dirname "$0")/.."
for s in gene_expression census_income acs_income california_housing census_education census_healthcare galaxies forest alphafold; do
  for t in cube logistic; do python3 experiments/e12_sim.py $s $t 200 2000 1000 mean >/dev/null; done
done
for s in census_healthcare galaxies forest alphafold; do python3 experiments/e12_sim.py $s logit 200 2000 1000 mean >/dev/null; done
for s in gene_expression census_income acs_income california_housing; do
  for t in cube_s logistic_s; do python3 experiments/e12_sim.py $s $t 200 2000 500 quant >/dev/null; done
done
echo "HUTIAN_WAKE: e12 simulation done"
