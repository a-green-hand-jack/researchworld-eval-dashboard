cd /hutian/repo/src
for rho in 0.5 0.9 0.99; do
python3 run_grid.py --world synth --params '{"mu": -1.1238699913372103, "sa": 1.8575540433207012, "sg": 0.47183378691508815, "tb": 0.06002276150814562, "sf": 0.5777111618302667, "rho": '$rho', "M": 60, "grp_from_menu": 1}' --reps 300 --ns 50,100,200,500 --Ks 5,10,25,50 --opts random --reporters R0,R1,R3b --seed 61 --out /hutian/work/results/synth_keff_rho$rho
done
