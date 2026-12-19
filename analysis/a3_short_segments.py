"""Addendum 3 (exploratory robustness, design committed before running): do very short segments drive the results at the top?

    python -m analysis.a3_short_segments

Screening with raw history ranked per mile / by count / without segments under 100 m; and promised-vs-delivered plans with segments
under 100 m not eligible. Output: analysis/results/a3_short_segments.csv
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

import analysis.allocate as A
import analysis.model as M
from analysis.a2_top import STRATS, ci, cluster_sum, clusters
from analysis.ablation_allocation import expectations

log = logging.getLogger("analysis.a3_short_segments")
MIN_M, DRAWS, SEED = 100.0, 2000, 0


def top(score, tie, miles, allowed, target):
    order = np.lexsort((-tie, -np.where(allowed, score, -np.inf)))
    m = np.zeros(len(score), bool)
    m[order[: int(np.searchsorted(np.cumsum(miles[order]), target)) + 1]] = True
    return m & allowed


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    s = M.load()
    miles, long = s.miles.values, s.length_m.values >= MIN_M
    cl = clusters(s)
    n_cl = cl.max() + 1
    rng = np.random.default_rng(SEED)
    CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
    ex = expectations(s)
    rows = []

    # 1. screening, top 5% of all road length
    y = s.ksi_te.values.astype(float)
    ytot = cluster_sum(cl, n_cl, y)
    ksi, inj = s.ksi_tr.values.astype(float), s.inj_tr.values.astype(float)
    eb = ex[STRATS["Empirical Bayes"]]["all"]["ksi"] / miles
    every = np.ones(len(s), bool)
    for name, hist, tie, ok in (("history per mile", ksi / miles, inj / miles, every), ("history by count", ksi, inj, every),
                                ("per mile, segments under 100 m left out", ksi / miles, inj / miles, long)):
        caps = {}
        for k, sc in (("raw history", hist), ("Empirical Bayes", eb)):
            m = top(sc, tie if k == "raw history" else inj / miles, miles, ok, 0.05 * miles.sum())
            yc = cluster_sum(cl, n_cl, np.where(m, y, 0))
            caps[k] = (yc.sum() / ytot.sum(), (CNT @ yc) / (CNT @ ytot))
        d = caps["Empirical Bayes"][1] - caps["raw history"][1]
        rows.append(dict(part="screening top 5%", variant=name, raw_history=round(caps["raw history"][0], 3), eb=round(caps["Empirical Bayes"][0], 3),
                         eb_vs_raw=round(caps["Empirical Bayes"][0] - caps["raw history"][0], 3), eb_vs_raw_ci=ci(d)))

    # 2. plans: promised vs delivered, trend-netted
    past = {"all": ksi / M.TR_Y, "pb": s.pb_tr.values / M.TR_Y * A.PB_KSI_SHARE}
    fut = {"all": y / M.TE_Y, "pb": s.pbksi_te.values / M.TE_Y}
    cp, cf = ({t: cluster_sum(cl, n_cl, v[t]) for t in v} for v in (past, fut))
    trend = {t: cf[t].sum() / cp[t].sum() for t in past}
    trend_d = {t: (CNT @ cf[t]) / (CNT @ cp[t]) for t in past}
    for vname, ok in (("all segments (as Addendum 2)", every), ("segments under 100 m not eligible", long)):
        elig = {k: v & ok for k, v in A.eligibility(s).items()}
        cand = {k: A.candidates(s, elig, ex[v], 1.0) for k, v in STRATS.items()}
        plan = A.solve_many({(k, B): (c, B, "ksi_avoided") for k, c in cand.items() for B in A.BUDGETS})
        for B in A.BUDGETS:
            out, dl = {}, {}
            for k, c in cand.items():
                tgt, crf = (c.t.map({t["id"]: t[f] for t in A.TREATMENTS}).values for f in ("target", "crf"))
                ch, cc, r = plan[k, B], cl[c.row.values], c.row.values
                prom = cluster_sum(cc, n_cl, np.where(ch, c.ksi_avoided.values, 0))
                d = {t: cluster_sum(cc, n_cl, np.where(ch & (tgt == t), crf * fut[t][r], 0)) for t in ("all", "pb")}
                out[k] = (sum(d[t].sum() / trend[t] for t in d) / prom.sum(), ci(sum((CNT @ d[t]) / trend_d[t] for t in d) / (CNT @ prom)))
                dl[k] = (d["all"] + d["pb"])
            e, h = dl["Empirical Bayes"], dl["raw history"]
            rows.append(dict(part="plans", variant=vname, budget=B, raw_history=round(out["raw history"][0], 3), raw_history_ci=out["raw history"][1],
                             eb=round(out["Empirical Bayes"][0], 3), eb_ci=out["Empirical Bayes"][1],
                             eb_vs_raw=round(e.sum() / h.sum(), 3), eb_vs_raw_ci=ci((CNT @ e) / (CNT @ h))))
        log.info("%s done", vname)
    out = pd.DataFrame(rows)
    out.to_csv(M.RESULTS / "a3_short_segments.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 45)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
