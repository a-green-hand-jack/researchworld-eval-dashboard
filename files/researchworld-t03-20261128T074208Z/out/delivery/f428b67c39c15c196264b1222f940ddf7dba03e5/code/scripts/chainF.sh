# d-curve, large D (reduced n) and ACS-PublicCoverage subsets
for D in 100 262; do for m in rf gbdt_logit lr_logit; do b=$((2*D+2048)); ./run.sh --dataset arrhythmia@$D --model $m --mseed 0 --n 20 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets $b,$((4*b)) --tag v1; done; done
for D in 12 16; do for m in rf gbdt_logit lr_logit; do b=$((2*D+2048)); ./run.sh --dataset acspc@$D --model $m --mseed 0 --n 40 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets $b,$((4*b)) --tag v1; done; done
