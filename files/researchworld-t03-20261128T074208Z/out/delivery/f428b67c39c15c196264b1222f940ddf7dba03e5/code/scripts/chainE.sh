# d-curve on Arrhythmia (random attribute subsets; default budget 2d+2048 and 4x), mseed 0
for D in 12 20 40; do for m in rf gbdt_logit lr_logit; do b=$((2*D+2048)); ./run.sh --dataset arrhythmia@$D --model $m --mseed 0 --n 40 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets $b,$((4*b)) --tag v1; done; done
