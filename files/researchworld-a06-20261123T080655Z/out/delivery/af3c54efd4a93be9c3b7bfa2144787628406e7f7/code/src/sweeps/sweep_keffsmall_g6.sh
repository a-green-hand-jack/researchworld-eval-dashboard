cd /hutian/repo/src
python3 run_grid.py --world synth --params '{"mu": -1.38, "sa": 1.8575540433207012, "sg": 1.5, "tb": 0.074, "sf": 0.5777111618302667, "rho": 0.99, "ngroups": 6, "M": 60}' --reps 300 --ns 50,100,200,500 --Ks 5,10,25,50 --opts random --reporters R0 --seed 76 --out /hutian/work/results/synth_keffsmall_g6
