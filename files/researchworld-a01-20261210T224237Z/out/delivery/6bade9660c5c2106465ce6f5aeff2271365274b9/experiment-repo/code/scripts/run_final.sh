#!/bin/sh
# Final analysis chain for one board (after the solver jobs 10-14, 40, 80-83, 95 have written RES): cases -> verdicts -> headline -> filter -> rule axis -> checks.
# usage: sh code/scripts/run_final.sh BOARD RES [B=2000]
set -e
BOARD=$1; RES=$2; B=${3:-2000}
python3 code/scripts/90_build_cases.py $BOARD $RES $RES/cases
python3 code/scripts/98_variant_cases.py $BOARD $RES/variants $RES/c8 $RES/variants/all_$BOARD.parquet
python3 code/scripts/91_verdicts.py $BOARD $RES/cases $RES/verdicts $B
python3 code/scripts/97_headline.py $BOARD $RES/cases/cases_$BOARD.parquet $RES/variants/all_$BOARD.parquet $RES/headline $B
python3 code/scripts/102_filter.py $BOARD $RES/cases/cases_$BOARD.parquet $RES/variants/all_$BOARD.parquet $RES/headline/filter_$BOARD.csv $B
python3 code/scripts/92_rule_axis.py $BOARD $RES/cases $RES/verdicts
python3 code/scripts/93_check_props.py $BOARD $RES/cases $RES/verdicts/props_check_$BOARD.json
python3 code/scripts/21_rule_axis.py $BOARD $RES $RES/summ
echo "HUTIAN_WAKE: final chain done $BOARD"
