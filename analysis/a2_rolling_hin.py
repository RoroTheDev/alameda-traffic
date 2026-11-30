"""Addendum 2, T3 (exploratory, design committed before running): a rebuilt HIN tested across rolling windows.

    python -m analysis.a2_rolling_hin

Build windows 2016-20, 2017-21, 2018-22, each tested on the next three years. Networks of equal length (the official HIN's
flagged length): (i) segments ranked by the HIN-style score (10 per ped/bike KSI, 5 per other ped/bike injury crash);
(ii) the same score smoothed into corridors (street name + city by score per mile, whole corridors, the last one partly);
(iii) Empirical Bayes (GLM + city, ped+bike injury model) trained on the build window, ranked by expected crashes;
(iv) the official 2024 HIN (2018-22 window only). Outcome: ped+bike KSI captured, out of sample and in sample.
Output: analysis/results/a2_rolling_hin.csv (aggregates only).
"""
from __future__ import annotations

import logging

import geopandas as gpd
import numpy as np
import pandas as pd

import analysis.model as M
from alameda_traffic.config import PROCESSED, RESTRICTED
from analysis.a2_top import ci, cluster_sum
from analysis.network_test import period_sum, rank_until

log = logging.getLogger("analysis.a2_rolling_hin")
WINDOWS = [((2016, 2020), (2021, 2023)), ((2017, 2021), (2022, 2024)), ((2018, 2022), (2023, 2025))]
KSI, INJ = ["n_ped_ksi", "n_bike_ksi"], ["n_ped_inj", "n_bike_inj"]
DRAWS, SEED = 2000, 0


def corridor_network(score, L, key, target):
    df = pd.DataFrame({"i": np.arange(len(score)), "score": score, "L": L, "key": key})
    g = df.groupby("key").agg(score=("score", "sum"), L=("L", "sum"))
    g["density"] = g.score / g.L
    g = g.sort_values(["density", "L"], ascending=[False, False])
    keep, cum = np.zeros(len(score), bool), 0.0
    members = df.groupby("key").i.apply(np.array)
    for k, row in g.iterrows():
        idx = members[k]
        if cum + row.L <= target:
            keep[idx] = True
            cum += row.L
            continue
        for i in idx[np.argsort(-score[idx], kind="stable")]:      # last corridor: its best segments until the length is reached
            if cum >= target:
                break
            keep[i] = True
            cum += L[i]
        break
    return keep


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    A = PROCESSED / "analysis"
    seg = gpd.read_parquet(A / "segments.parquet")
    seg = pd.DataFrame(seg.drop(columns="geometry")).reset_index(drop=True)
    panel = pd.read_parquet(A / "segment_year.parquet")
    ids = seg.segment_id
    L, aadt = seg.length_m.values, seg.hpms_aadt.fillna(0).values
    key = np.where(seg.name.isna(), "seg" + ids.astype(str), seg.name.astype(str) + "|" + seg.place.fillna("none").astype(str))
    cl = pd.factorize(key)[0]
    n_cl = cl.max() + 1
    rng = np.random.default_rng(SEED)
    CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
    hin = pd.read_parquet(RESTRICTED / "analysis" / "segment_networks.parquet").set_index("segment_id").reindex(ids).HIN_2024.fillna(False).values.astype(bool)
    target = L[hin].sum()
    log.info("official HIN flagged length %.0f mi (%.1f%%)", target / 1609.344, 100 * target / L.sum())

    rows = []
    orig = (M.TRAIN, M.TR_Y, M.TEST, M.TE_Y)
    for build, test in WINDOWS:
        ksi_b = period_sum(panel, KSI, build).reindex(ids, fill_value=0).values
        inj_b = period_sum(panel, INJ, build).reindex(ids, fill_value=0).values
        score = 10 * ksi_b + 5 * np.maximum(inj_b - ksi_b, 0)
        nets = {"segment ranking (HIN-style score)": rank_until(score, L, target, aadt),
                "corridor-smoothed (HIN-style score)": corridor_network(score, L, key, target)}
        M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = build, build[1] - build[0] + 1, test, test[1] - test[0] + 1
        s = M.load().set_index("segment_id").reindex(ids)
        X = M.matrix(s.reset_index(), True)
        y = s.pb_tr.values.astype(float)
        expo = (s.miles * M.TR_Y).values
        m = M.fit_glm(X, y, expo)
        rate = np.asarray(np.exp(M.sm.add_constant(X, has_constant="add") @ m.params))
        eb = M.eb_rate(rate, y, s.miles.values, M.nb_alpha(y, rate * expo)) * s.miles.values
        nets["Empirical Bayes (expected crashes)"] = rank_until(eb, L, target, aadt)
        if build == (2018, 2022):
            nets["official 2024 HIN"] = hin
        for period, yrs in (("out of sample", test), ("in sample (build years)", build)):
            yv = period_sum(panel, KSI, yrs).reindex(ids, fill_value=0).values.astype(float)
            ytot = cluster_sum(cl, n_cl, yv)
            caps = {}
            for name, mask in nets.items():
                yc = cluster_sum(cl, n_cl, np.where(mask, yv, 0))
                caps[name] = (yc.sum() / ytot.sum(), (CNT @ yc) / (CNT @ ytot))
            ref = "official 2024 HIN" if "official 2024 HIN" in caps else "corridor-smoothed (HIN-style score)"
            for name, (pt, d) in caps.items():
                rows.append(dict(build=f"{build[0]}-{build[1]}", test=f"{test[0]}-{test[1]}", period=period, network=name,
                                 length_share=round(float(L[nets[name]].sum() / L.sum()), 4), crashes=int(yv.sum()),
                                 captured=round(float(pt), 3), captured_ci=ci(d), reference=ref,
                                 minus_reference=round(float(pt - caps[ref][0]), 3) if name != ref else np.nan,
                                 minus_reference_ci=ci(d - caps[ref][1]) if name != ref else None))
        log.info("build %s done", build)
        pd.DataFrame(rows).to_csv(M.RESULTS / "a2_rolling_hin.csv", index=False)
    M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = orig
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 40)
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
