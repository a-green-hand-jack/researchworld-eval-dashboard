#!/bin/sh
# usage: src/hlmeanjob.sh   -- H6 ablation: fa imputer with recency-weighted column means only (loadings and psi unweighted); tag _hlm10/_hlm25/_hlm50.  Same blocks and test rows as hljob.sh.
cd "$(dirname "$0")/.."
for b in mteb_eng mteb_wide olb_all62 olb_mmlu57 olb_head6 olb2_head6; do
  case $b in mteb_*) mt=0;; olb_all62|olb_mmlu57) mt=300;; *) mt=600;; esac
  for blk in temporal w50 w25; do
    case $blk in temporal) sp="--split temporal"; tg="";; w50) sp="--split window --win 0.5,0.75"; tg="_w50";; w25) sp="--split window --win 0.25,0.5"; tg="_w25";; esac
    ids=""
    for hl in 0.1 0.25 0.5; do
      id=$(python3 -c "print(int($hl*100))")
      ids="$ids $id"
    done
    ht-resource run local-compute -- sh -c "for hl in 0.1 0.25 0.5; do id=\$(python3 -c \"print(int(\$hl*100))\"); sh src/runjob.sh hlm_${b}_${blk}_\$id --board $b $sp --out results/raw --transform z --mmax 2000 --max_test $mt --selectors Aout --imputers fa --hl \$hl --hl_mode mean --save_preds 0 --tag ${tg}_hlm\$id; done"
  done
done
