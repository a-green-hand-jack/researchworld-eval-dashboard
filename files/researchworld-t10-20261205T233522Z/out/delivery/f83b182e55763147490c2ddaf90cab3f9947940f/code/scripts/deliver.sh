#!/bin/sh
# Copy the delivered paths of this repository into a checkout of the delivery repository (paper-repo, branch dev):
#   sh scripts/deliver.sh /path/to/paper-repo-checkout
# code/  <- src, scripts, README.md, DESIGN.md, RULE_CHANGES.md, RESULTS.md, REPRODUCE.md;  results/ <- results/*.csv|md (not results/raw)
set -e
D="$1"
mkdir -p "$D/code" "$D/results"
rm -rf "$D/code/src" "$D/code/scripts"
cp -r src scripts "$D/code/"
find "$D/code" -name __pycache__ -prune -exec rm -rf {} +
cp README.md DESIGN.md RULE_CHANGES.md RESULTS.md REPRODUCE.md "$D/code/"
for f in results/*.csv results/*.md; do
  case "$f" in results/e3_cell_summary.csv) [ -e results/.e3_complete ] || continue;; esac  # withheld while E3 is partial
  [ -e "$f" ] && cp "$f" "$D/results/"
done
exit 0
