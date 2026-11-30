"""Addendum 2, T1 (exploratory, design committed before running): promised vs delivered benefits at the top of the list.

    python -m analysis.a2_top

Plans from the allocate.py knapsack (2022 split), built from raw history or Empirical Bayes, with 3/5/7 years of history.
Promised = sum of CRF x expected yearly crashes the plan used; delivered = sum of CRF x 2023-25 crashes per year on the same
streets, divided by the countywide change in that crash type (trend netting). Plus a screening version (top 1/5/10% of length).
Outputs: analysis/results/a2_top_plans.csv, analysis/results/a2_top_screening.csv
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

import analysis.allocate as A
import analysis.model as M
from analysis.ablation_allocation import expectations, solve

log = logging.getLogger("analysis.a2_top")
WINDOWS = {"7 yr (2016-22)": (2016, 2022), "5 yr (2018-22)": (2018, 2022), "3 yr (2020-22)": (2020, 2022)}
STRATS = {"raw history": "optimised: raw past crashes", "Empirical Bayes": "optimised: model (EB)"}
FRACS = (0.01, 0.05, 0.10)
DRAWS, SEED = 2000, 0


def clusters(s):
    key = np.where(s.name.isna(), "seg" + s.segment_id.astype(str), s.street.astype(str) + "|" + s.city.astype(str))
    return pd.factorize(key)[0]


def cluster_sum(cl, n_cl, v):
    return np.bincount(cl, weights=np.asarray(v, float), minlength=n_cl)


def ci(a):
    lo, hi = np.nanpercentile(a, [2.5, 97.5])
    return round(float(lo), 3), round(float(hi), 3)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    rng = np.random.default_rng(SEED)
    plans, screens = [], []
    orig = (M.TRAIN, M.TR_Y)
    for wname, win in WINDOWS.items():
        M.TRAIN, M.TR_Y = win, win[1] - win[0] + 1
        s = M.load()
        cl = clusters(s)
        n_cl = cl.max() + 1
        CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
        # countywide yearly totals, past (same quantity the plans promise) and future
        past = {"all": s.ksi_tr.values / M.TR_Y, "pb": s.pb_tr.values / M.TR_Y * A.PB_KSI_SHARE}
        fut = {"all": s.ksi_te.values / M.TE_Y, "pb": s.pbksi_te.values / M.TE_Y}
        cp = {t: cluster_sum(cl, n_cl, past[t]) for t in past}
        cf = {t: cluster_sum(cl, n_cl, fut[t]) for t in fut}
        trend = {t: float(cf[t].sum() / cp[t].sum()) for t in past}
        trend_d = {t: (CNT @ cf[t]) / (CNT @ cp[t]) for t in past}
        log.info("%s: countywide trend (later / earlier per year): all KSI %.3f, ped+bike KSI %.3f", wname, trend["all"], trend["pb"])

        ex = expectations(s)
        elig = A.eligibility(s)
        for sname, key in STRATS.items():
            c = A.candidates(s, elig, ex[key], 1.0)
            tgt = c.t.map({t["id"]: t["target"] for t in A.TREATMENTS}).values
            crf = c.t.map({t["id"]: t["crf"] for t in A.TREATMENTS}).values
            f_all, f_pb = fut["all"][c.row.values], fut["pb"][c.row.values]
            deliv = crf * np.where(tgt == "all", f_all, f_pb)
            for B in A.BUDGETS:
                chosen, status, gap = solve(c, B, "ksi_avoided")
                prom_c = cluster_sum(cl[c.row.values], n_cl, np.where(chosen, c.ksi_avoided.values, 0))
                d_all = cluster_sum(cl[c.row.values], n_cl, np.where(chosen & (tgt == "all"), deliv, 0))
                d_pb = cluster_sum(cl[c.row.values], n_cl, np.where(chosen & (tgt == "pb"), deliv, 0))
                promised, delivered = prom_c.sum(), d_all.sum() + d_pb.sum()
                netted = d_all.sum() / trend["all"] + d_pb.sum() / trend["pb"]
                P = CNT @ prom_c
                raw_d = (CNT @ (d_all + d_pb)) / P
                net_d = ((CNT @ d_all) / trend_d["all"] + (CNT @ d_pb) / trend_d["pb"]) / P
                plans.append(dict(window=wname, strategy=sname, budget=B, options=int(chosen.sum()),
                                  share_road_diet=round(float((chosen & (c.t.values == "R14")).sum() / max(chosen.sum(), 1)), 3),
                                  promised_ksi_avoided_per_yr=round(promised, 3), delivered_raw=round(delivered, 3),
                                  delivered_netted=round(netted, 3), ratio_raw=round(delivered / promised, 3),
                                  ratio_raw_ci=ci(raw_d), ratio_netted=round(netted / promised, 3), ratio_netted_ci=ci(net_d),
                                  trend_all=round(trend["all"], 3), trend_pb=round(trend["pb"], 3), solver_status=status, solver_gap=gap))
                log.info("%s | %s | $%.0fM: promised %.2f, delivered %.2f, netted ratio %.3f", wname, sname, B / 1e6, promised, delivered, netted / promised)
            pd.DataFrame(plans).to_csv(M.RESULTS / "a2_top_plans.csv", index=False)

        # screening version: top x% of length by raw KSI history rate or by EB KSI rate (all modes)
        miles = s.miles.values
        tie = s.inj_tr.values / (miles * M.TR_Y)
        hist_rate = s.ksi_tr.values / (miles * M.TR_Y)
        eb_ksi = ex["optimised: model (EB)"]["all"]["ksi"]          # EB expected KSI per year
        for rname, score, expected in (("raw history", hist_rate, past["all"]), ("Empirical Bayes", eb_ksi / miles, eb_ksi)):
            order = np.lexsort((-tie, -score))
            cum = np.cumsum(miles[order])
            for f in FRACS:
                k = int(np.searchsorted(cum, f * miles.sum())) + 1
                m = np.zeros(len(s), bool)
                m[order[:k]] = True
                e_c, f_c = cluster_sum(cl, n_cl, np.where(m, expected, 0)), cluster_sum(cl, n_cl, np.where(m, fut["all"], 0))
                ratio = f_c.sum() / e_c.sum() / trend["all"]
                draws = (CNT @ f_c) / (CNT @ e_c) / trend_d["all"]
                screens.append(dict(window=wname, ranking=rname, top_share_of_length=f, segments=int(m.sum()),
                                    expected_or_past_ksi_per_yr=round(float(e_c.sum()), 2), later_ksi_per_yr=round(float(f_c.sum()), 2),
                                    ratio_netted=round(float(ratio), 3), ratio_netted_ci=ci(draws)))
        pd.DataFrame(screens).to_csv(M.RESULTS / "a2_top_screening.csv", index=False)
    M.TRAIN, M.TR_Y = orig
    pd.set_option("display.width", 250, "display.max_columns", 30, "display.max_rows", 200)
    print(pd.DataFrame(plans).drop(columns=["solver_status", "solver_gap"]).to_string(index=False))
    print()
    print(pd.DataFrame(screens).to_string(index=False))


if __name__ == "__main__":
    main()
