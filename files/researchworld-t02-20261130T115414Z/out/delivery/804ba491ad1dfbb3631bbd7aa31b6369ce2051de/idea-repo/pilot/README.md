# Idea-role pilot (not the study's sweep code)
`pilot.py` trains one embedding-MLP or 1-layer transformer on (a+b) mod p with full-batch AdamW and logs train/val accuracy, loss and total parameter norm every 50 steps; optional init scale and a weight rescale at a given step.
Runs (seed 0, torch CPU, 1 thread): `mlp 97 0.3 128 {1,0.3,3} 1e-3 30000`; rescale: `... 1 1e-3 30000 0 out.json 1.0 200 {0.5,0.1,2}`; `tf 113 0.3 128 1 1e-3 15000`.
Single seed each: they motivate the idea and the design, they are not evidence for the paper's claims. Results are in `out/*.json` (`t_fit`, `t_gen`, `log=[step, train_acc, val_acc, train_loss, val_loss, norm]`); unfinished runs have no file.

Further results (seed 0): λ=3 → t_gen 9900; rescale s=2 at step 200 → t_gen 13900 (+1450 steps vs λ=1 baseline 12450; norm at t_gen 71.4). Exploratory scan (`scan.sh`: MLP d ∈ {32,64,128,256} × seeds 1,2, plus scale-matched rescale twins `mlp_rs*_matched` with η→sη, λ→λ/s) was started after `../PREDICTIONS.md` was committed; its results are not in this commit.

Transformer reference (`out/tf_ref.json`, seed 0, p=113, a+b, d=128, f=0.3, λ=1, η=1e-3): t_fit=150, val ≈ 0.30 (commutative-pair shortcut) until ≈7k, t_gen=8450; ‖θ‖ 113 → 31.7.
