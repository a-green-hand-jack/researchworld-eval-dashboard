import sys; sys.path.insert(0, "/hutian/repo/src")
import os; os.environ["SHAPREL_OUT"] = "/hutian/out/pilot"
import numpy as np, analysis as A
for mn, ex in [("lr","shap_default"),("xgb","shap_default"),("xgb","shap_l1off")]:
    rec = A.load_setup("german", mn, "/hutian/out/pilot"); R = A.load_runs("german", mn, ex, "F", "/hutian/out/pilot")
    n = R["phi"].shape[0]; res = A.run_metrics(R["phi"], rec["phiF"][:n])
    p, adq = A.instance_adequacy(res)
    print(mn, ex, "grid", R["grid"], "n", n)
    print(" adequate frac by B", adq.mean(0).round(2))
    print(" mean cap3        ", res["cap3"].mean((0,2)).round(3))
    print(" mean top1 agree  ", res["top1"].mean((0,2)).round(3), " SD over inst of per-inst top1 mean at default:", res["top1"].mean(2)[:,4].std().round(3))
    print(" mean sign_err    ", res["sign_err"].mean((0,2)).round(3))
    print(" mean rel_l2      ", res["rel_l2"].mean((0,2)).round(3))
    print(" rows (inst0)", R["rows"][0,:,0], "secs/run mean", R["secs"].mean((0,2)).round(2))
