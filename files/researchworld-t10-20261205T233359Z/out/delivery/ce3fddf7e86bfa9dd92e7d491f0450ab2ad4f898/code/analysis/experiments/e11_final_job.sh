cd /hutian/repo
E11_PROCS=4 python3 experiments/e11_quantile.py 500 > results/e11_quantile.log 2>&1 && python3 experiments/e11_check.py > results/e11_check.log 2>&1
echo "HUTIAN_WAKE: e11 final rerun done"
