#!/bin/bash
# launch table jobs for German (sharded). usage: launch_tables.sh
cd /hutian/repo
launch() { # model nshards
  m=$1; n=$2; per=$((200/n))
  for ((s=0;s<n;s++)); do
    lo=$((s*per)); hi=$((lo+per))
    ht-resource run local-compute --cwd /hutian/repo --cpus 1 --memory 4000 --note "tables german $m $lo-$hi" -- python3 -I scripts/tables.py german $m $lo $hi
  done
}
launch rf 20
launch mlp 10
launch gb 5
launch lr 2
