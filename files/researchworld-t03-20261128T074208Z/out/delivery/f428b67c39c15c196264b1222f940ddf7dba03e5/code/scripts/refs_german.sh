for s in 0 1 2; do ./runpy.sh src/make_refs.py --dataset german --model lr --mseed $s --n 100 --method exact_lr --tag v1; done
./runpy.sh src/make_refs.py --dataset german --model lr --mseed 0 --n 50 --method exact_lr --tag main
./runpy.sh src/make_refs.py --dataset german --model gbdt --mseed 0 --n 30 --method exact --tag v1x
./runpy.sh src/make_refs.py --dataset german --model mlp --mseed 0 --n 30 --method exact --tag v1x
