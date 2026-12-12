"""Shell payloads of the experiment grids (one string per job).  Each payload is run from the repository root with
PYTHONPATH=code and FLIP_REV set to the code revision.  `python3 code/scripts/payloads.py` prints them as `name<TAB>cmd`
(the jobs of the delivered results are exactly these)."""
NBA = [f"nba:{y}-{y}" for y in range(1947, 2016)]
MT = [f"{b}{s}" for b in ("mt_human", "mt_gpt4") for s in [""] + [":t1", ":t2"] + [f":cat={c}" for c in
      "writing roleplay reasoning math coding extraction stem humanities".split()]]
E2 = "python3 -u code/scripts/run_claims.py --dataset {ds} --adv {adv} --relax-pairs 100000 --random-baseline --boot 500"
E2B = "python3 -u code/scripts/e2b_bootk.py --dataset {ds} --adv {adv} --boot 100 --pairs {pairs}"


JUDGES = ["Athene-70B", "Hermes-3-Llama-3.1-70B", "Meta-Llama-3-70B-Instruct", "Meta-Llama-3-8B-Instruct", "Meta-Llama-3-8B",
          "Mistral-7B-Instruct-v0.1", "Mistral-7B-Instruct-v0.2", "Mistral-7B-OpenOrca", "Mixtral-8x7B-Instruct-v0.1", "OpenHermes-2-Mistral-7B",
          "OpenHermes-2.5-Mistral-7B", "Qwen2-72B-Instruct", "StableBeluga-7B", "Starling-LM-7B-alpha", "dolphin-2.1-mistral-7b",
          "dolphin-2.5-mixtral-8x7b", "zephyr-7b-beta"]


def chunks(xs, m):
    return [xs[i::m] for i in range(m)]


def jobs():
    J = {}
    for ds in ["arena55k", "arena140k", "arena140k:en", "arena140k:nonen"]:
        for adv in ("remove", "flip"):
            J[f"e2_{ds}_{adv}"] = E2.format(ds=ds, adv=adv)
    for i, ch in enumerate(chunks(MT, 3)):
        J[f"e2_mt_{i}"] = "; ".join(E2.format(ds=ds, adv=adv) for ds in ch for adv in ("remove", "flip"))
    for i, ch in enumerate(chunks(NBA, 4)):
        J[f"e2_nba_{i}"] = "; ".join(E2.format(ds=ds, adv=adv) for ds in ch for adv in ("remove", "flip"))
    # rank-rule claims (fliplib/rule.py): top-10 models of every dataset, both adversaries
    RULE = "python3 -u code/scripts/run_rule.py --dataset {ds} --adv {adv}"
    for ds in ["arena55k", "arena140k", "arena140k:en", "arena140k:nonen"]:
        J[f"rule_{ds}"] = "; ".join(RULE.format(ds=ds, adv=adv) for adv in ("remove", "flip"))
    J["rule_mt"] = "; ".join(RULE.format(ds=ds, adv=adv) for ds in MT for adv in ("remove", "flip"))
    for i, ch in enumerate(chunks(NBA, 4)):
        J[f"rule_nba_{i}"] = "; ".join(RULE.format(ds=ds, adv=adv) for ds in ch for adv in ("remove", "flip"))
    # E5: calibration
    J["e5_arena_mt"] = "; ".join(f"python3 -u code/scripts/e5_calibration.py --dataset {ds}" for ds in ["arena55k", "arena140k", "mt_human", "mt_human:t1", "mt_human:t2", "mt_gpt4", "mt_gpt4:t1", "mt_gpt4:t2"])
    for i, ch in enumerate(chunks(NBA, 2)):
        J[f"e5_nba_{i}"] = "; ".join(f"python3 -u code/scripts/e5_calibration.py --dataset {ds}" for ds in ch)
    # E2b: bootstrap of k*
    for ds in ["arena55k", "arena140k"]:
        for adv in ("remove", "flip"):
            J[f"e2b_{ds}_{adv}"] = E2B.format(ds=ds, adv=adv, pairs=60)
    J["e2b_mt"] = "; ".join(E2B.format(ds=ds, adv=adv, pairs=15) for ds in ["mt_human", "mt_gpt4", "mt_human:t1", "mt_human:t2", "mt_gpt4:t1", "mt_gpt4:t2"] for adv in ("remove", "flip"))
    for i, ch in enumerate(chunks(NBA, 3)):
        J[f"e2b_nba_{i}"] = "; ".join(E2B.format(ds=ds, adv=adv, pairs=30) for ds in ch for adv in ("remove", "flip"))
    # E7 scaling (fixed population claims) and E6 matched n (claims re-derived per subsample)
    E7 = "python3 -u code/scripts/e7_subsample.py --dataset {ds} --claims fixed --fracs {fr} --reps 20 --pairs 40 --boot 60 --shard {i}/{m}"
    for ds, fr, m in [("arena55k", "0.0625,0.125,0.25,0.5,1", 8), ("arena140k", "0.0625,0.125,0.25,0.5,1", 8),
                      ("mt_human", "0.125,0.25,0.5,1", 2), ("mt_gpt4", "0.125,0.25,0.5,1", 2), ("nba:2006-2015", "0.0625,0.125,0.25,0.5,1", 4)]:
        for i in range(m):
            J[f"e7_{ds}_{i}"] = E7.format(ds=ds, fr=fr, i=i, m=m)
    E6 = "python3 -u code/scripts/e7_subsample.py --dataset {ds} --claims derived --ns 1000,2000 --reps 20 --pairs 60 --boot 60 --out results/e6 --shard {i}/{m}"
    for ds in ["arena55k", "arena140k", "mt_human", "mt_gpt4", "nba:2006-2015"]:
        J[f"e6_{ds}"] = E6.format(ds=ds, i=0, m=1)
    # E8 robustness: ridge strength, ties dropped
    E8 = "python3 -u code/scripts/run_claims.py --dataset {ds} --adv {adv} --relax-pairs 100000 --boot 200 --out results/e8 {tag} {extra}"
    big = ["arena55k", "arena140k", "mt_human", "mt_gpt4"]
    nba5 = [[f"nba:{y}-{y}"] for y in range(1950, 2016, 5)]   # one job per season
    for ds in big + nba5:
        names = ds if isinstance(ds, list) else [ds]
        extra = "" if isinstance(ds, list) or ds.startswith("mt") else "--pair-sample 150"
        cmds = []
        for nm in names:
            for adv in ("remove", "flip"):
                for lam in (0.01, 1.0):
                    cmds.append(E8.format(ds=nm, adv=adv, tag=f"--tag __lam{lam}", extra=extra + f" --lam {lam}"))
                cmds.append(E8.format(ds=nm + "+notie", adv=adv, tag="", extra=extra))
        J[f"e8_{names[0]}"] = "; ".join(cmds)
    # E6a-ii: crowd vs LLM-judge labels on the same Arena-55k battles (needs votes_cache/arena55k_judges.parquet from e6a_arena_prep.py)
    for src in ["crowd"] + JUDGES:
        for adv in ("remove", "flip"):
            J[f"e6a_arena_{src}_{adv}"] = f"python3 -u code/scripts/e6a_arena.py --source {src} --adv {adv}"
    # E6a-ii tie-handled variant: the 24,721 battles on which the crowd and all 17 judges give a decision
    for src in ["crowd"] + JUDGES:
        for adv in ("remove", "flip"):
            J[f"e6a_arena_notie_{src}_{adv}"] = f"python3 -u code/scripts/e6a_arena.py --source {src} --adv {adv} --notie"
    # E10: light-tailed reference for the ratio k_fo/(z sqrt n): supported pair claims of the independent units (needs results/e2)
    E10 = "python3 -u code/scripts/e10_light_tail.py --dataset {ds} --adv {adv}"
    MTCAT = [f"{b}:cat={c}" for b in ("mt_human", "mt_gpt4") for c in "writing roleplay reasoning math coding extraction stem humanities".split()]
    for ds in ["arena55k", "arena140k"]:
        J[f"e10_{ds}"] = "; ".join(E10.format(ds=ds, adv=adv) for adv in ("remove", "flip"))
    J["e10_mt"] = "; ".join(E10.format(ds=ds, adv=adv) for ds in MTCAT for adv in ("remove", "flip"))
    for i, ch in enumerate(chunks(NBA, 6)):
        J[f"e10_nba_{i}"] = "; ".join(E10.format(ds=ds, adv=adv) for ds in ch for adv in ("remove", "flip"))
    # E1 exact reference
    # certified lower bound on the MT-Bench designs (fliplib/certify.py)
    for ds in MT:
        for adv in ("remove", "flip"):
            J[f"e1_certify_{ds}_{adv}"] = f"python3 -u code/scripts/e1_certify.py --dataset {ds} --adv {adv}"
    J["e1_bruteforce"] = "python3 -u code/scripts/e1_bruteforce.py --n 240 --kmax 9"
    return J


def local_jobs():
    """Jobs run on the local host (small): E0, F1 witnesses, E5 anchor, E6a, E9."""
    J = {"e0": "python3 -u code/scripts/e0_data.py", "e5_anchor": "python3 -u code/scripts/e5_anchor.py"}
    for ds in ["arena55k", "arena140k", "mt_human", "mt_gpt4"]:
        J[f"f1_{ds}"] = f"python3 -u code/scripts/f1_witness.py --dataset {ds}"
    for adv in ("remove", "flip"):
        J[f"e6a_{adv}"] = f"python3 -u code/scripts/e6a_paired.py --adv {adv} --out results/e6a_{adv}"
    for ds in ["arena55k", "arena140k", "mt_human", "mt_gpt4"] + [f"nba:{y}-{y}" for y in (2006, 2010, 2015)]:
        J[f"e9_{ds}"] = f"python3 -u code/scripts/e9_inject.py --dataset {ds} --pairs 60"
    return J


if __name__ == "__main__":
    import subprocess, sys
    J = {**jobs(), **local_jobs()}
    if len(sys.argv) > 1:  # python3 code/scripts/payloads.py NAME  -> run that job here (from the repository root, PYTHONPATH=code)
        subprocess.run(J[sys.argv[1]], shell=True, check=True)
    else:
        for k, v in jobs().items():
            print(f"{k}\t{v}")
