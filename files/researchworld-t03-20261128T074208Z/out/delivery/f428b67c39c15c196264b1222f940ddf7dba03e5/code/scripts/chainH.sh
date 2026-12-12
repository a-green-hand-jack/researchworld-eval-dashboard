# rerun of the lr_logit d-curve cells that failed in chain E before the no-categorical-column fix in models.FastPipe
for D in 12 20; do b=$((2*D+2048)); ./run.sh --dataset arrhythmia@$D --model lr_logit --mseed 0 --n 40 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets $b,$((4*b)) --tag v1; done
