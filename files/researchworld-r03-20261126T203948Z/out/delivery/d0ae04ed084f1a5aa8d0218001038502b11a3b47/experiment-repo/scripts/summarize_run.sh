#!/bin/bash
# usage: scripts/summarize_run.sh RUN_DIR NAME [B]   -> /hutian/data/agg/NAME, /hutian/data/sum/NAME[, NAME__cat:<category>]
set -e
RUN=$1; NAME=$2; B=${3:-1000}
python3 -W ignore -m src.aggregate $RUN /hutian/data/agg/$NAME
python3 -W ignore -m src.summarize /hutian/data/agg/$NAME /hutian/data/sum/$NAME --B $B --prefix rand
for c in $(python3 -W ignore -c "
import pandas as pd
r=pd.read_parquet('/hutian/data/agg/$NAME/errors.parquet',columns=['rep']).rep.unique()
print(' '.join(sorted(x for x in r if x.startswith('cat:'))))"); do
  python3 -W ignore -m src.summarize /hutian/data/agg/$NAME /hutian/data/sum/${NAME}__$c --B $B --prefix $c
done
