# ACS-PublicCoverage (d=18): default budget and 4x, kernel_default included
for s in 0 1; do for m in rf gbdt_logit lr_logit; do ./run.sh --dataset acspc --model $m --mseed $s --n 50 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets 2084,8336 --tag v1; done; done
