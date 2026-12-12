#!/bin/bash
# C5 bridge on the CIFAR-10 CNN (final epoch 16 as fixed in advance; epoch 6 as a lower-accuracy sensitivity run), 200 splits
mkdir -p results/bridge
for e in 16 6; do python3 -u code/experiments/run_bridge.py results/predictors/logits_ep$e.npy results/predictors/y_test.npy results/bridge/cifar10_ep$e --R 200; done
