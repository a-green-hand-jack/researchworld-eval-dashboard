"""Load sweep outputs and classify runs (definitions of the Brief, frozen in prereg/PREREG.md)."""
import glob, json, os
import numpy as np

def load(outdir):
    runs = []
    for f in sorted(glob.glob(os.path.join(outdir, "*.npz"))):
        z = np.load(f, allow_pickle=False)
        meta = json.loads(str(z["meta"]))
        cfg = meta["cfg"]
        for r in meta["runs"]:
            s = r["seed"]
            T = {k: z[f"s{s}_{k}"] for k in ("step", "train_acc", "val_acc", "train_loss", "val_loss", "wnorm", "extra_acc", "all_acc")}
            runs.append(dict(cell=os.path.basename(f)[:-4], cfg=cfg, seed=s, T=T, wall=r["batch_wall"], bs=r["batch_size"]))
    return runs

def first_hit(step, acc, thr):
    i = np.nonzero(acc >= thr)[0]
    return int(step[i[0]]) if len(i) else None

def times(run, thr=0.99, thr_val=None):
    """t_train (train real+distractor acc >= thr) and t_val (held-out acc >= thr_val, default thr)."""
    T = run["T"]
    thr_val = thr if thr_val is None else thr_val
    return first_hit(T["step"], T["all_acc"], thr), first_hit(T["step"], T["val_acc"], thr_val)

def regime(run, theta=10.0, thr=0.99, min_step=20, thr_val=None):
    """R1 no-fit, R2 joint, R3 grok, R4 stuck, 'inc' inconclusive (see Brief). Returns (regime, t_train, t_val, flags)."""
    B = run["cfg"]["budget"]
    tt, tv = times(run, thr, thr_val)
    flag = None
    if tt is None:
        return ("R1" if tv is None else "R2*"), tt, tv, flag   # val99 without train99 cannot happen with val⊂ train-all for real labels; flagged
    if tt <= min_step: flag = "res_limit"
    if tv is None:
        return ("R4" if tt <= B / 2 else "inc"), tt, tv, flag
    ratio = tv / max(tt, 1)
    return ("R3" if ratio >= theta else "R2"), tt, tv, flag
