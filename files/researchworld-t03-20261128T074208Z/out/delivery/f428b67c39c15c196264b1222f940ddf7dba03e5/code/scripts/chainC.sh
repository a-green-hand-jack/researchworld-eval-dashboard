for s in 0 1 2; do ./run.sh --dataset acsemp --model mlp --mseed $s --n 50 --R 20 --explainers kernel,unbiased --budgets 32,128,520,1040,2080,4160 --tag v1; done
./run.sh --dataset acsemp --model mlp --mseed 0 --n 50 --R 20 --explainers permutation,leverage --budgets 32,128,520,1040,2080,4160 --tag v1p
