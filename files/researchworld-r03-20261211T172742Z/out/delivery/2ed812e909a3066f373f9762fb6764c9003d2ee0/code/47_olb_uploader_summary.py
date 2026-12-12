"""Organisation hold-out on OLB (PREREG Addendum 2: 'grouping by uploader instead'; experiment-repo#9 item 1): G with whole uploaders held out (717 groups) beside G with family stems held out (475 groups),
same 50 C/T splits, S0 and S6 + P5, same grid and margins. Per grouping: floor RMSE, floor MSE over the T1-predicted noise (the ratio of the ladder diagnostics), S6-S0 gain (+90% bounds, verdicts at 0 and delta_floor),
excess over floor, k*(delta_floor, 2 delta_floor, 0.25 floor) measured and predicted (grid values, with bootstrap bounds). usage: python 47_olb_uploader_summary.py <results_dir> (olb/ and olb_uploader/)"""
import os, sys, pandas as pd
R = sys.argv[1]; rows = []
for lab, d in [("family stem", "olb"), ("uploader", "olb_uploader")]:
    c = pd.read_csv(os.path.join(R, d, "ct_curves.csv")); c = c[(c.split == "G") & (c.subset == "fixed") & (c.method == "S6+P5")].set_index("k")
    x = pd.read_csv(os.path.join(R, d, "ct_contrast.csv")); x = x[(x.split == "G") & (x.subset == "fixed") & (x.rule == "S6") & (x.inf == "P5")].set_index("k")
    ds = pd.read_csv(os.path.join(R, d, "ct_decomposition.csv")); ds = ds[(ds.split == "G") & (ds.subset == "fixed")].set_index("k")
    ks = pd.read_csv(os.path.join(R, d, "ct_kstar.csv")); ks = ks[(ks.split == "G") & (ks.subset == "fixed")].set_index("epsilon_name")
    for k in c.index:
        rows.append(dict(grouping=lab, n_groups=int(c.loc[k, "n_groups"]), n_models=int(c.loc[k, "n_models_at_k"]), k=k, floor_rmse=c.loc[k, "floor_raw"], rmse_S6=c.loc[k, "rmse_raw"],
                         excess=c.loc[k, "excess_raw"], excess_lo=c.loc[k, "excess_lo"], excess_hi=c.loc[k, "excess_hi"], excess_t1=c.loc[k, "excess_t1"],
                         gain_S6_vs_S0=x.loc[k, "gain_mean"], gain_lo90=x.loc[k, "lo90"], gain_hi90=x.loc[k, "hi90"], delta_floor=x.loc[k, "delta_floor"], verdict_floor=x.loc[k, "verdict_floor"],
                         t1_predicted_gain=x.loc[k, "t1_predicted_gain"], floor_mse_over_pred_noise=(ds.loc[k, "noise_pred"] + ds.loc[k, "noise_misfit"]) / ds.loc[k, "noise_pred"],
                         **{f"{e}_{w}": ks.loc[e, c_] for e in ["delta_floor", "2delta_floor", "frac_0.25"] for w, c_ in [("kstar", "k_emp"), ("kstar_lo", "k_emp_lo"), ("kstar_hi", "k_emp_hi"), ("kpred", "k_pred")]}))
df = pd.DataFrame(rows); df.round(4).to_csv(os.path.join(R, "olb_uploader", "summary_vs_stem.csv"), index=False)
print(df.round(3).to_string())
