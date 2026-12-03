s=open('/work/analysis.py').read()
a=s.index("def select_candidate")
b=s.index("# ----------------------------------------------------------------------------\ndef main")
new='''def select_candidate(tab):
    """Choose the row count from the whole comparison table.

    Every candidate is compared on: training NLL, BIC (and its per-parameter
    cost expressed as a required NLL gain), leave-one-stream-out held-out NLL
    (per-stream paired gains), row usage, assignment certainty and row
    distinctness (symbol usage and next-symbol ordering behaviour).

    Granularity K is accepted over K-1 only if the step is supported by
      (a) a positive training gain,
      (b) a held-out gain that is positive on *every* held-out stream and
          whose paired t statistic across streams exceeds T_MIN (so it is a
          reproducible out-of-sample gain, not one-step noise on one stream),
      (c) K being admissible: every row nontrivially used (>= MIN_USAGE of
          the mass) and every pair of rows distinct (JS >= MIN_JS) in symbol
          usage or in next-symbol (local ordering) behaviour.
    The first unsupported step ends the search.  BIC is reported but is not
    the sole arbiter: with ~12k observations over a 32-symbol alphabet it is
    very conservative, and here it stops at a granularity where held-out
    likelihood still improves consistently on every stream.
    """
    tab = tab.copy().reset_index(drop=True)
    N = tab.attrs["N"]
    cv = tab.attrs["cv"]
    thr = np.log(N) / N / 2.0                          # BIC cost of 1 param, per-obs NLL units
    tab["admissible"] = [bool((r.min_usage >= MIN_USAGE) and
                              (r.K == 1 or max(r.min_js_symbols, r.min_js_next) >= MIN_JS))
                         for _, r in tab.iterrows()]
    gain = -tab.nll.diff().fillna(0).values            # nll_{K-1} - nll_K
    cvgain = -tab.cv_nll.diff().fillna(0).values
    dparam = tab.n_free.diff().fillna(0).values
    tstat, pos = np.zeros(len(tab)), np.zeros(len(tab))
    for i in range(1, len(tab)):
        dd = cv[tab.K[i]] - cv[tab.K[i - 1]]
        sd = dd.std(ddof=1)
        tstat[i] = dd.mean() / (sd / np.sqrt(len(dd))) if sd > 0 else np.inf
        pos[i] = (dd > 0).mean()
    tab["gain"], tab["cv_gain"] = gain, cvgain
    tab["bic_threshold_gain"] = dparam * thr
    tab["cv_gain_t"], tab["cv_gain_frac_streams_positive"] = tstat, pos
    chosen = int(tab.K.iloc[0])
    for i in range(1, len(tab)):
        if gain[i] > 0 and pos[i] == 1.0 and tstat[i] >= T_MIN and tab.admissible[i]:
            chosen = int(tab.K.iloc[i])
        else:
            break
    return chosen, tab


'''
s=s[:a]+new+s[b:]
s=s.replace("SEED = 20240611","T_MIN = 3.0            # paired t over held-out streams required for a granularity step\nSEED = 20240611")
s=s.replace('    tab.attrs["N"] = N\n','    tab.attrs["N"] = N\n    tab.attrs["cv"] = {r["K"]: r["cv_ll"] for r in results}\n')
open('/work/analysis.py','w').write(s)
