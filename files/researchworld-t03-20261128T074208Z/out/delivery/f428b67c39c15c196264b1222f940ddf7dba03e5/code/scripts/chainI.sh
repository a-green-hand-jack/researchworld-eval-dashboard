# remainder of chain F after it was ended by the world (no output for 1800 s inside arrhythmia@262 gbdt_logit, so D=262 was dropped): ACS-PublicCoverage d-curve, one job per D
D=$1; for m in gbdt_logit lr_logit; do b=$((2*D+2048)); ./run.sh --dataset acspc@$D --model $m --mseed 0 --n 40 --R 20 --explainers kernel,kernel_default,permutation,unbiased,leverage --budgets $b,$((4*b)) --tag v1; done
