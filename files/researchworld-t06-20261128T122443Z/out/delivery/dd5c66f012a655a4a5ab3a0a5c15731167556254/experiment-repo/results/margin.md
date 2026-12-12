# Equivalence margin (set from the pilot; fixed before the test run)

Pilot boards: {'ArenaB5': np.int64(5), 'ArenaM30': np.int64(14), 'NBA': np.int64(33)} (NBA seasons 1947-1979; Arena-55k half A, M30 chunks of 1230 votes).

Board summary = mean over F2 conclusions (r<=10) of log tau (removal, naive-bootstrap z).

          count    mean     std
dataset                        
ArenaB5       5 -0.9748  0.0698
ArenaM30     14 -0.8622  0.0501
NBA          33 -0.5901  0.1277

Pooled within-design SD of board summary: 0.0970

margin = max(0.2, pooled SD) = **0.2000** (log units; exp(+-margin) = x1.221)

Expected 95% CI half-width at the test sample (36 NBA, 14 Arena-M30 boards) = 0.0493; reachable (half-width < margin)
