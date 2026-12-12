#!/bin/bash
# MT-Bench subsets, both adversaries
export PYTHONPATH=code
for ds in mt_human mt_human:t1 mt_human:t2 mt_gpt4 mt_gpt4:t1 mt_gpt4:t2 $(for c in writing roleplay reasoning math coding extraction stem humanities; do echo mt_human:cat=$c mt_gpt4:cat=$c; done) arena140k:en arena140k:nonen; do
 for adv in remove flip; do python3 -u code/scripts/run_claims.py --dataset $ds --adv $adv --relax-pairs 15; done
done
