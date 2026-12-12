# Clean-checkout replay

`local-compute` job `job-4b92e3bd1a` ran `bash run_all.sh /hutian/repo/data /hutian/work-final-replay` from a clean LFS checkout of `paper-repo` at `76d61c5a5e47a210f6817ca8242aa865c7907387`. The job used the three cached, SHA-256-verified public inputs; its time does not include a fresh internet download. It exited 0 after about 31 minutes elapsed on the shared CPU resource. The manuscript integration head `83ad0cda35ef78a444add1e004e13b01a45b9134` has identical code, LFS attributes and archived artifacts; only `reproduction/README.md` and `reproduction/RESULTS.md` changed in those paths.

The replay regenerated all 98 manifest-listed artifacts and passed package verification. Comparison with the delivered manifest found identical paths and 58 byte-identical artifacts (including all stored draw arrays). In the remaining 40, recursive comparison of JSON values and the decoded gzip JSONL repeat records found differences only in elapsed-time fields (`seconds`, `prep_seconds`, `wall_seconds`, and `search_seconds`). This reproduces the numerical evidence and case decisions, not the original measured timings.

- Audit: 20 documents, 511 unique witness refits, 190 interval certificates, 45 integer thresholds, and 180 paired case-budget checks.
- Repeat views: 180 documents, 2,700 targets, 2,167 unique witness refits, and 900 integer thresholds; replay used the wrapper's default non-proof repeat check.
- Resampling: 43,000 draws and 38,664,000 draw–pair sign checks. The latter counts decisions, not independent draws.
