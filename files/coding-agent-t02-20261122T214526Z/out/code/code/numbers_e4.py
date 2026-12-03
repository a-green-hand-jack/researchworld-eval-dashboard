# executed inside make_numbers.py
e4 = load("e4_scope"); e4["op"] = e4.op.fillna("add")
put("EfourRuns", len(e4), "{:d}")
q = e4[e4.op == "quad"]
put("EfourQuadRuns", len(q), "{:d}"); put("EfourQuadGen", int(q.gen.sum()), "{:d}")
put("EfourQuadValMin", float(q.final_val.min()), "{:.2f}"); put("EfourQuadValMax", float(q.final_val.max()), "{:.2f}")
put("EfourQuadFit", int(q.fit.sum()), "{:d}")
sm = pd.read_csv(os.path.join(TAB, "e4_summary.csv"))
ok = sm[sm.Ttrain_slope.notna()]
put("EfourNCondFrac", len(ok), "{:d}")
put("EfourTrainMin", float(ok.Ttrain_slope.min()), "{:.2f}"); put("EfourTrainMax", float(ok.Ttrain_slope.max()), "{:.2f}")
put("EfourTrainHiMax", float(ok.Ttrain_hi.max()), "{:.2f}")
put("EfourRhoPos", int((ok.rho_slope > 0).sum()), "{:d}"); put("EfourRhoPosCIpos", int((ok.rho_lo > 0).sum()), "{:d}"); put("EfourRhoNeg", int((ok.rho_slope < 0).sum()), "{:d}")
put("EfourValSlopeMin", float(ok.Tval_slope.min()), "{:.2f}"); put("EfourValSlopeMax", float(ok.Tval_slope.max()), "{:.2f}")
put("EfourValNeg", int((ok.Tval_slope < 0).sum()), "{:d}")
put("EfourPNinetySevenGen", int(e4[e4.p == 97].gen.sum()), "{:d}"); put("EfourPNinetySevenRuns", int((e4.p == 97).sum()), "{:d}")
put("EfourCensoredNonQuad", int(((~e4.gen) & (e4.op != "quad")).sum()), "{:d}"); put("EfourRunsNonQuad", int((e4.op != "quad").sum()), "{:d}")
