"""Addendum 2, T2 (exploratory, design committed before running): can anything rank streets with no serious-crash history?

    python -m analysis.a2_tail

Tail = segments with no KSI (any mode) in 2016-22. Outcomes: 2023-25 KSI (all modes) and ped+bike KSI.
Within the tail: share of its later KSI on the top 5% / 10% of its length, by the model alone (GBM/GLM + city, trained on
2016-22), EB, raw all-injury history, road class, HPMS volume; and the PSN against an equal-length model ranking.
Street-clustered bootstrap, differences vs the GBM + city model. Output: analysis/results/a2_tail.csv (aggregates only).
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

import analysis.model as M
from alameda_traffic.config import RESTRICTED
from analysis.a2_top import ci, cluster_sum, clusters

log = logging.getLogger("analysis.a2_tail")
DRAWS, SEED = 2000, 0


def top_mask(score, miles, tie, frac):
    order = np.lexsort((-tie, -score))
    k = int(np.searchsorted(np.cumsum(miles[order]), frac * miles.sum())) + 1
    m = np.zeros(len(score), bool)
    m[order[:k]] = True
    return m


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    s = M.load()
    n = len(s)
    allm = np.ones(n, bool)
    pred, sev, alpha = M.run_experiment(s, "temporal", [(allm, allm)])
    res, store = M.evaluate(s, pred, sev, alpha, "temporal")
    net = pd.read_parquet(RESTRICTED / "analysis" / "segment_networks.parquet").set_index("segment_id").reindex(s.segment_id)
    psn = net.PSN_2024.fillna(False).values.astype(bool)

    tail = s.ksi_tr.values == 0
    miles_all = s.miles.values
    cl_all = clusters(s)
    rows = []
    for oc, ycol, inj_col in (("ksi", "ksi_te", "inj_tr"), ("pb", "pbksi_te", "pb_tr")):
        y_all = s[ycol].values.astype(float)
        rows.append(dict(outcome=oc, method="(descriptive) share of later KSI on segments with no KSI in 2016-22",
                         value=round(float(y_all[tail].sum() / y_all.sum()), 3),
                         note=f"tail = {tail.mean():.1%} of segments, {miles_all[tail].sum() / miles_all.sum():.1%} of length"))
        idx = np.flatnonzero(tail)
        y, miles, cl = y_all[idx], miles_all[idx], cl_all[idx]
        n_cl = cl_all.max() + 1
        rng = np.random.default_rng(SEED)
        CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
        tie = s[inj_col].values[idx] / (miles * M.TR_Y)
        scores = {"GBM + city (model alone)": store[(oc, "GBM + city")][0][idx],
                  "GLM + city (model alone)": store[(oc, "GLM + city")][0][idx],
                  "EB (GBM + city)": store[(oc, "EB (GBM + city)")][0][idx],
                  "all-injury history (raw)": tie,
                  "road class only": store[(oc, "road class only")][0][idx],
                  "HPMS traffic volume": s.hpms_aadt.fillna(0).values[idx]}
        ytot = cluster_sum(cl, n_cl, y)
        base = {}
        for frac in (0.05, 0.10):
            for name, sc in scores.items():
                m = top_mask(sc, miles, tie if name != "all-injury history (raw)" else np.zeros(len(sc)), frac)
                yc = cluster_sum(cl, n_cl, np.where(m, y, 0))
                d = (CNT @ yc) / (CNT @ ytot)
                if name.startswith("GBM"):
                    base[frac] = d
                rows.append(dict(outcome=oc, method=name, top_share_of_tail_length=frac, captured=round(float(yc.sum() / ytot.sum()), 3),
                                 captured_ci=ci(d), diff_vs_gbm_ci=ci(d - base[frac]) if not name.startswith("GBM") else None))
            rows.append(dict(outcome=oc, method="random (= length share)", top_share_of_tail_length=frac, captured=frac))
        # PSN inside the tail vs an equal-length GBM ranking inside the tail
        p = psn[idx]
        share = miles[p].sum() / miles.sum()
        m_gbm = top_mask(scores["GBM + city (model alone)"], miles, tie, share)
        yp, yg = cluster_sum(cl, n_cl, np.where(p, y, 0)), cluster_sum(cl, n_cl, np.where(m_gbm, y, 0))
        dp, dg = (CNT @ yp) / (CNT @ ytot), (CNT @ yg) / (CNT @ ytot)
        rows.append(dict(outcome=oc, method="PSN (its tail length)", top_share_of_tail_length=round(float(share), 3),
                         captured=round(float(yp.sum() / ytot.sum()), 3), captured_ci=ci(dp), diff_vs_gbm_ci=ci(dp - dg),
                         note=f"equal-length GBM ranking captures {yg.sum() / ytot.sum():.3f}"))
        log.info("%s done", oc)
    out = pd.DataFrame(rows)
    out.to_csv(M.RESULTS / "a2_tail.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 90)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
