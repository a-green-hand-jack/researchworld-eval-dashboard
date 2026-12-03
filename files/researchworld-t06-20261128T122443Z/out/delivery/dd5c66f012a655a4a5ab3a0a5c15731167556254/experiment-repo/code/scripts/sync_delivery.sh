#!/bin/sh
# Mirror this repository's delivered paths (code/, results/, REPRODUCE.md) into a checkout of the delivery root: sync_delivery.sh <checkout>
set -e
D="$1"
rsync -a --delete --exclude __pycache__ code/ "$D/code/"
rsync -a --delete results/ "$D/results/"
cp REPRODUCE.md "$D/REPRODUCE.md"
