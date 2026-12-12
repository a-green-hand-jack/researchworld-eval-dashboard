#!/bin/sh
# usage: scripts/sync_to_delivery.sh PAPER_REPO_CHECKOUT   -> copies the committed code and results (HEAD) into <checkout>/code/
set -e
D="$1/code"; rm -rf "$D"; mkdir -p "$D"
git archive HEAD pwci scripts tests results REPRODUCE.md requirements.txt | tar -x -C "$D"
rm -rf "$D/results/raw"; rm -f "$D/scripts/sync_to_delivery.sh"; mv "$D/REPRODUCE.md" "$D/README.md"
