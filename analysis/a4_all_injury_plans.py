"""Addendum 4 (exploratory, design committed before running): does a plan built on all injury crashes do as well as Empirical Bayes?

    python -m analysis.a4_all_injury_plans

Output: analysis/results/a4_plans.csv, analysis/results/a4_screening.csv
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

import analysis.allocate as A
import analysis.model as M
from analysis.a2_top import STRATS, ci, cluster_sum, clusters
from analysis.ablation_allocation import expectations

log = logging.getLogger("analysis.a4_all_injury_plans")
SPLITS = [((2016, 2020), (2021, 2023)), ((2016, 2021), (2022, 2024)), ((2016, 2022), (2023, 2025))]
DRAWS, SEED = 2000, 0


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    orig = (M.TRAIN, M.TR_Y, M.TEST, M.TE_Y)
    data, jobs = {}, {}
    for tr, te in SPLITS:
        M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = tr, tr[1] - tr[0] + 1, te, te[1] - te[0] + 1
        s = M.load()
        ex, elig = expectations(s), A.eligibility(s)
        ksi, inj, pb = (s[f"{o}_tr"].values / M.TR_Y for o in ("ksi", "inj", "pb"))
        share = ksi.sum() / inj.sum()
        exps = {"EB": (ex[STRATS["Empirical Bayes"]], "ksi_avoided"), "raw KSI": (ex[STRATS["raw history"]], "ksi_avoided"),
                "all-injury": (A.expected(s, "h", inj * share, inj, pb), "ksi_avoided"), "raw dollars": (ex[STRATS["raw history"]], "dollar_benefit")}
        cand = {k: (A.candidates(s, elig, e, 1.0), obj) for k, (e, obj) in exps.items()}
        name = f"{tr[0]}-{tr[1]} / {te[0]}-{te[1]}"
        data[name] = dict(s=s, cand=cand, eb=ex[STRATS["Empirical Bayes"]]["all"]["ksi"], past_all=ksi, past_pb=pb * A.PB_KSI_SHARE,
                          fut_all=s.ksi_te.values / M.TE_Y, fut_pb=s.pbksi_te.values / M.TE_Y, share=share)
        jobs.update({(name, k, B): (c, B, obj) for k, (c, obj) in cand.items() for B in A.BUDGETS})
    M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = orig
    log.info("%d knapsacks to solve", len(jobs))
    plan = A.solve_many(jobs)
    log.info("solved")

    rows = []
    for name, d in data.items():
        s, cl = d["s"], clusters(d["s"])
        n_cl = cl.max() + 1
        rng = np.random.default_rng(SEED)
        CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
        past, fut = ({t: cluster_sum(cl, n_cl, d[f"{w}_{t}"]) for t in ("all", "pb")} for w in ("past", "fut"))
        for B in A.BUDGETS:
            got, netted = {}, {}
            for k, (c, _) in d["cand"].items():
                r, ch = c.row.values, plan[name, k, B]
                tgt, crf = (c.t.map({t["id"]: t[f] for t in A.TREATMENTS}).values for f in ("target", "crf"))
                g = {t: cluster_sum(cl[r], n_cl, np.where(ch & (tgt == t), crf * d[f"fut_{t}"][r], 0)) for t in ("all", "pb")}
                got[k] = g["all"] + g["pb"]
                prom = cluster_sum(cl[r], n_cl, np.where(ch, c.ksi_avoided.values, 0))
                net = sum(g[t].sum() / (fut[t].sum() / past[t].sum()) for t in g) / prom.sum()
                netted[k] = (net, ci(sum((CNT @ g[t]) / ((CNT @ fut[t]) / (CNT @ past[t])) for t in g) / (CNT @ prom)))
            for k in got:
                rows.append(dict(split=name, budget=B, plan=k, options=int(plan[name, k, B].sum()), ksi_avoided_per_yr=round(got[k].sum(), 3),
                                 vs_raw_ksi=round(got[k].sum() / got["raw KSI"].sum(), 3), vs_raw_ksi_ci=ci((CNT @ got[k]) / (CNT @ got["raw KSI"])),
                                 eb_over_plan=round(got["EB"].sum() / got[k].sum(), 3), eb_over_plan_ci=ci((CNT @ got["EB"]) / (CNT @ got[k])),
                                 delivered_over_promised=round(netted[k][0], 3) if k != "raw dollars" else np.nan,
                                 delivered_over_promised_ci=netted[k][1] if k != "raw dollars" else None))
    pd.DataFrame(rows).to_csv(M.RESULTS / "a4_plans.csv", index=False)

    d = data[list(data)[-1]]                       # 2022 split: screening
    s, cl = d["s"], clusters(d["s"])
    miles, n_cl = s.miles.values, cl.max() + 1
    rng = np.random.default_rng(SEED)
    CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
    y = s.ksi_te.values.astype(float)
    ytot = cluster_sum(cl, n_cl, y)
    ksi, inj = s.ksi_tr.values.astype(float), s.inj_tr.values.astype(float)
    none = np.zeros(len(s))
    scores = {("KSI history", "per mile"): (ksi / miles, inj / miles), ("KSI history", "by count"): (ksi, inj),
              ("KSI history, ties not broken by injuries", "by count"): (ksi, s.hpms_aadt.fillna(0).values),
              ("all-injury history", "per mile"): (inj / miles, none), ("all-injury history", "by count"): (inj, none),
              ("EB", "per mile"): (d["eb"] / miles, none), ("EB", "by count"): (d["eb"], none)}
    scr = []
    for f in (0.05, 0.10):
        caps = {}
        for k, (sc, tie) in scores.items():
            order = np.lexsort((-tie, -sc))
            m = np.zeros(len(s), bool)
            m[order[: int(np.searchsorted(np.cumsum(miles[order]), f * miles.sum())) + 1]] = True
            yc = cluster_sum(cl, n_cl, np.where(m, y, 0))
            caps[k] = (yc.sum() / ytot.sum(), (CNT @ yc) / (CNT @ ytot))
        ref = caps["EB", "per mile"]
        for (k, how), (pt, dr) in caps.items():
            scr.append(dict(top_share_of_length=f, ranking=k, ranked=how, captured=round(float(pt), 3), captured_ci=ci(dr),
                            eb_per_mile_minus_this=round(float(ref[0] - pt), 3), eb_per_mile_minus_this_ci=ci(ref[1] - dr)))
    pd.DataFrame(scr).to_csv(M.RESULTS / "a4_screening.csv", index=False)
    pd.set_option("display.width", 260, "display.max_columns", 20, "display.max_rows", 200)
    print(pd.DataFrame(rows).to_string(index=False))
    print(pd.DataFrame(scr).to_string(index=False))


if __name__ == "__main__":
    main()
