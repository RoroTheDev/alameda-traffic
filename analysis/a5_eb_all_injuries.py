"""Addendum 5 (exploratory, design committed before running): Empirical Bayes applied to all injury crashes.

    python -m analysis.a5_eb_all_injuries
    python -m analysis.a5_eb_all_injuries --train-share   # sensitivity, see docs/CORRECTION_2026-12-18.md; writes a5_plans_train_share.csv

Output: analysis/results/a5_plans.csv, analysis/results/a5_screening.csv
"""
from __future__ import annotations

import argparse
import logging

import numpy as np
import pandas as pd

import analysis.allocate as A
import analysis.model as M
from analysis.a2_top import STRATS, ci, cluster_sum, clusters
from analysis.a4_all_injury_plans import DRAWS, SEED, SPLITS
from analysis.ablation_allocation import expectations
import analysis.sm_compat as sm

log = logging.getLogger("analysis.a5_eb_all_injuries")
NEW, PLANS = "EB all-injury", ["EB all-injury", "all-injury", "EB", "raw KSI"]


def eb_injuries(s) -> np.ndarray:
    """EB expected injury crashes per year and segment; same steps as ablation_allocation.expectations."""
    miles, Xc, y = s.miles.values, M.matrix(s, True), s.inj_tr.values.astype(float)
    expo = miles * M.TR_Y
    m = M.fit_glm(Xc, y, expo)
    rate = np.asarray(np.exp(sm.add_constant(Xc, has_constant="add") @ m.params))
    return M.eb_rate(rate, y, miles, M.nb_alpha(y, rate * expo)) * miles


def draws(n_cl):
    rng = np.random.default_rng(SEED)
    return np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)


def main(train_share=False):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    orig = (M.TRAIN, M.TR_Y, M.TEST, M.TE_Y)
    data, jobs = {}, {}
    for tr, te in SPLITS:
        M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = tr, tr[1] - tr[0] + 1, te, te[1] - te[0] + 1
        s = M.load()
        if train_share:                     # KSI share of ped+bike injuries from the training years only
            A.PB_KSI_SHARE = s.pbksi_tr.sum() / s.pb_tr.sum()
        ex, elig = expectations(s), A.eligibility(s)
        ksi, inj, pb = (s[f"{o}_tr"].values / M.TR_Y for o in ("ksi", "inj", "pb"))
        share, ebk = ksi.sum() / inj.sum(), ex[STRATS["Empirical Bayes"]]
        ebi = eb_injuries(s)
        exps = {NEW: A.expected(s, "x", ebi * share, ebi, ebk["pb"]["ksi"] / A.PB_KSI_SHARE), "all-injury": A.expected(s, "h", inj * share, inj, pb),
                "EB": ebk, "raw KSI": ex[STRATS["raw history"]]}
        name = f"{tr[0]}-{tr[1]} / {te[0]}-{te[1]}"
        cand = {k: A.candidates(s, elig, exps[k], 1.0) for k in PLANS}
        data[name] = dict(s=s, cand=cand, score={NEW: ebi, "all-injury": inj, "EB": ebk["all"]["ksi"], "raw KSI": ksi},
                          past=dict(all=ksi, pb=pb * A.PB_KSI_SHARE), fut=dict(all=s.ksi_te.values / M.TE_Y, pb=s.pbksi_te.values / M.TE_Y))
        jobs.update({(name, k, B): (c, B, "ksi_avoided") for k, c in cand.items() for B in A.BUDGETS})
    M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = orig
    log.info("%d knapsacks to solve", len(jobs))
    plan = A.solve_many(jobs, workers=12)
    log.info("solved")

    crf_of, tgt_of = ({t["id"]: t[f] for t in A.TREATMENTS} for f in ("crf", "target"))
    rows = []
    for name, d in data.items():
        cl = clusters(d["s"])
        n = cl.max() + 1
        col, G = {}, []

        def add(key, idx, v):
            col[key] = len(G)
            G.append(cluster_sum(cl[idx], n, v))
        every = np.arange(len(cl))
        for t in ("all", "pb"):
            add(("past", t), every, d["past"][t])
            add(("fut", t), every, d["fut"][t])
        for k, c in d["cand"].items():
            r, tgt, crf = c.row.values, c.t.map(tgt_of).values, c.t.map(crf_of).values
            for B in A.BUDGETS:
                ch = plan[name, k, B]
                for t in ("all", "pb"):
                    add((k, B, t), r, np.where(ch & (tgt == t), crf * d["fut"][t][r], 0))
                add((k, B, "promise"), r, np.where(ch, c.ksi_avoided.values, 0))
        G = np.column_stack(G)
        S = np.vstack([G.sum(0), draws(n) @ G.astype(np.float32)])            # row 0 = point estimate, then the draws
        g = lambda *key: S[:, col[key if len(key) > 1 else key[0]]]
        trend = {t: g("fut", t) / g("past", t) for t in ("all", "pb")}
        for B in A.BUDGETS:
            got = {k: g(k, B, "all") + g(k, B, "pb") for k in PLANS}
            for k in PLANS:
                net = sum(g(k, B, t) / trend[t] for t in trend) / g(k, B, "promise")
                rel = got[NEW] / got[k]
                rows.append(dict(split=name, budget=B, plan=k, options=int(plan[name, k, B].sum()), ksi_avoided_per_yr=round(float(got[k][0]), 3),
                                 new_over_plan=round(float(rel[0]), 3), new_over_plan_ci=ci(rel[1:]),
                                 delivered_over_promised=round(float(net[0]), 3), delivered_over_promised_ci=ci(net[1:])))
    out = pd.DataFrame(rows)
    if train_share:
        out.to_csv(M.RESULTS / "a5_plans_train_share.csv", index=False)
        print(out.to_string(index=False))
        return
    out.to_csv(M.RESULTS / "a5_plans.csv", index=False)

    old = pd.read_csv(M.RESULTS / "a4_plans.csv")
    j = out.merge(old, on=["split", "budget", "plan"], suffixes=("", "_a4"))
    log.info("check against a4: %d plans, largest difference in KSI avoided %.4f, in delivered/promised %.4f", len(j),
             (j.ksi_avoided_per_yr - j.ksi_avoided_per_yr_a4).abs().max(), (j.delivered_over_promised - j.delivered_over_promised_a4).abs().max())

    d = data[list(data)[-1]]
    s, cl = d["s"], clusters(d["s"])
    n, miles, y = cl.max() + 1, s.miles.values, s.ksi_te.values.astype(float)
    C, scr = draws(n), []
    for where, keep in (("all segments", np.ones(len(s), bool)), ("tail (no KSI 2016-22)", s.ksi_tr.values == 0)):
        idx = np.flatnonzero(keep)
        mi, tot = miles[idx], cluster_sum(cl[idx], n, y[idx])
        for f in (0.05, 0.10):
            cap = {}
            for k in PLANS:
                if where != "all segments" and k == "raw KSI":
                    continue
                order = np.lexsort((-s.inj_tr.values[idx] / mi if k == "raw KSI" else np.zeros(len(idx)), -d["score"][k][idx] / mi))
                m = np.zeros(len(idx), bool)
                m[order[: int(np.searchsorted(np.cumsum(mi[order]), f * mi.sum())) + 1]] = True
                yc = cluster_sum(cl[idx], n, np.where(m, y[idx], 0))
                cap[k] = (yc.sum() / tot.sum(), (C @ yc.astype(np.float32)) / (C @ tot.astype(np.float32)))
            for k, (pt, dr) in cap.items():
                scr.append(dict(where=where, top_share_of_length=f, ranking=k, captured=round(float(pt), 3), captured_ci=ci(dr),
                                new_minus_this=round(float(cap[NEW][0] - pt), 3), new_minus_this_ci=ci(cap[NEW][1] - dr)))
    pd.DataFrame(scr).to_csv(M.RESULTS / "a5_screening.csv", index=False)
    pd.set_option("display.width", 260, "display.max_columns", 20, "display.max_rows", 200)
    print(out.to_string(index=False))
    print(pd.DataFrame(scr).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--train-share", action="store_true")
    main(ap.parse_args().train_share)
