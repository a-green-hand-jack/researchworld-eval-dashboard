#!/bin/bash
# Copy the delivered paths (code/, results/, REPRODUCE.md) into a clone of paper-repo (dev). usage: deliver.sh /path/to/paper-clone [--bulk]
# --bulk also copies the per-case arrays (npz/jbl; Git LFS patterns in .gitattributes of the target)
D=$1; R=/hutian/repo
mkdir -p $D/code $D/results
rsync -a --delete --exclude __pycache__ $R/src $R/scripts $R/PROTOCOL.md $D/code/
rsync -a --delete --exclude __pycache__ $R/third_party $D/code/
cp $R/REPRODUCE.md $D/REPRODUCE.md
INC="--include=*/ --include=*.parquet --include=*.csv --include=*.json"
[ "$2" = "--bulk" ] && INC="$INC --include=*.npz --include=*.jbl"
rsync -a $INC --exclude='*' --exclude=ckpt/ $R/results/ $D/results/
