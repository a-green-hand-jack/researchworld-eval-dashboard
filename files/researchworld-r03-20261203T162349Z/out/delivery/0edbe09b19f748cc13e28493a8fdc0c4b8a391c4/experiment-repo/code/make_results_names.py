NAMES = {"mteb_eng_v2": "MTEB(eng, v2)", "mteb_eng_v1": "MTEB(eng, v1)", "mteb_multi": "MTEB(Multilingual, v2)",
         "mteb_sparse": "MTEB full matrix (tasks with >=40 models, models with >=15 tasks)", "olb": "Open LLM Leaderboard (6 benchmarks)",
         "helm_lite": "HELM Lite v1.13.0 (10 core scenarios)"}
PIN = {"mteb_eng_v2": "embeddings-benchmark/results @6dabbcc68c28 (MTEB(eng, v2) tasks; models with >=80% of tasks)",
       "mteb_eng_v1": "embeddings-benchmark/results @6dabbcc68c28 (MTEB(eng, v1) tasks; models with >=80% of tasks)",
       "mteb_multi": "embeddings-benchmark/results @6dabbcc68c28 (MTEB(Multilingual, v2) tasks; models with >=80% of tasks)",
       "mteb_sparse": "embeddings-benchmark/results @6dabbcc68c28 (all tasks; sparse)",
       "olb": "open-llm-leaderboard/contents @9c09a7cae433 (non-flagged, latest submission per model, complete rows)",
       "helm_lite": "HELM Lite v1.13.0 core_scenarios.json (mean win rate column dropped)"}
