#!/bin/bash
# every real-data split run of results/real (the configuration of each is also in results/real/<name>_cfg.json); ~15 s per run on a free core
# needs: bash code/data/fetch_data.sh; results/predictors/ (delivered; regenerate with code/predictors/*)
set -e
python3 -u code/experiments/run_real.py cifar10h:10 results/real/cifar10h_ep10 --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py cifar10h:16 results/real/cifar10h_ep16 --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py cifar10h:16 results/real/cifar10h_ep16_eps1e-1 --R 200 --alpha 0.1 --eps 0.1 --seed 0
python3 -u code/experiments/run_real.py cifar10h:16 results/real/cifar10h_ep16_eps1e-2 --R 200 --alpha 0.1 --eps 0.01 --seed 0
python3 -u code/experiments/run_real.py cifar10h:16 results/real/cifar10h_ep16_eps1e-6 --R 200 --alpha 0.1 --eps 1e-06 --seed 0
python3 -u code/experiments/run_real.py cifar10h:3 results/real/cifar10h_ep3 --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py cifar10h:6 results/real/cifar10h_ep6 --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py chaos_mnli:deberta_v3_nli results/real/mnli_deberta --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py chaos_mnli:roberta_large_mnli results/real/mnli_roberta --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py chaos_mnli:roberta_large_mnli results/real/mnli_roberta_eps1e-2 --R 200 --alpha 0.1 --eps 0.01 --seed 0
python3 -u code/experiments/run_real.py chaos_mnli:roberta_large_mnli results/real/mnli_roberta_eps1e-6 --R 200 --alpha 0.1 --eps 1e-06 --seed 0
python3 -u code/experiments/run_real.py chaos_snli:deberta_v3_nli results/real/snli_deberta --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py chaos_snli:roberta_large_mnli results/real/snli_roberta --R 200 --alpha 0.1 --eps 0.001 --seed 0
python3 -u code/experiments/run_real.py chaos_snli:roberta_large_mnli results/real/snli_roberta_eps1e-2 --R 200 --alpha 0.1 --eps 0.01 --seed 0
python3 -u code/experiments/run_real.py chaos_snli:roberta_large_mnli results/real/snli_roberta_eps1e-6 --R 200 --alpha 0.1 --eps 1e-06 --seed 0
