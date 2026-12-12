#!/bin/bash
# Fetches the public data and the pre-trained NLI models into $CPC_DATA (default /hutian/data) and /hutian/models (needs network). Records checksums.
set -e
D=${CPC_DATA:-/hutian/data}; mkdir -p "$D"/{cifar10h,chaosnli,cifar10} /hutian/models
cd "$D"
# CIFAR-10H (Peterson et al., ICCV 2019): github.com/jcpeterson/cifar-10h, no licence file in the repository (licence NOT stated; record as such)
for f in cifar10h-probs.npy cifar10h-counts.npy; do curl -sSL -o cifar10h/$f https://raw.githubusercontent.com/jcpeterson/cifar-10h/master/data/$f; done
# ChaosNLI v1.0 (Nie et al., EMNLP 2020), CC BY-NC 4.0, via the HF community mirror earino/chaosnli pinned at revision bf8d66a1d3434ac8b90ffc392b1b5e44bdf7e439
R=bf8d66a1d3434ac8b90ffc392b1b5e44bdf7e439
for f in chaosNLI_snli chaosNLI_mnli_m chaosNLI_alphanli; do curl -sSL -o chaosnli/$f.jsonl https://huggingface.co/datasets/earino/chaosnli/resolve/$R/raw/$f.jsonl; done
# CIFAR-10 python version, md5 c58f30108f718f92721af3b95e74349a
curl -sSL -o cifar10/cifar-10-python.tar.gz https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz
echo "c58f30108f718f92721af3b95e74349a  cifar10/cifar-10-python.tar.gz" | md5sum -c -
(cd cifar10 && tar xzf cifar-10-python.tar.gz)
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download("FacebookAI/roberta-large-mnli", revision="2a8f12d27941090092df78e4ba6f0928eb5eac98", local_dir="/hutian/models/FacebookAI__roberta-large-mnli", allow_patterns=["*.json","*.txt","model.safetensors"])
snapshot_download("cross-encoder/nli-deberta-v3-base", revision="6c749ce3425cd33b46d187e45b92bbf96ee12ec7", local_dir="/hutian/models/cross-encoder__nli-deberta-v3-base", allow_patterns=["*.json","*.txt","*.model","*.safetensors","*.bin"])
PY
md5sum cifar10h/*.npy; sha256sum chaosnli/*.jsonl
