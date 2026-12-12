for s in 0 1 2; do ./run.sh --dataset acsemp --model rf --mseed $s --n 50 --R 20 --explainers kernel,permutation,unbiased,leverage --budgets 32,128,520,1040,2080,4160 --tag v1; done
