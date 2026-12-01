"""Addendum 2, T6a (exploratory, design committed before running): Oakland's 2018 and 2024 HINs tested on later crashes.

    python -m analysis.a2_city_hin

Layers: Oakland's public ArcGIS HIN layers, saved under data/manual/hin_layers/ (not redistributed; no licence on the layers).
Output: analysis/results/a2_oakland_hin.csv (aggregates only).
"""
from __future__ import annotations

import logging

import geopandas as gpd
import numpy as np
import pandas as pd

import analysis.model as M
from alameda_traffic.config import PROCESSED, REPO_ROOT
from analysis.a2_rolling_hin import corridor_network
from analysis.a2_top import ci, cluster_sum
from analysis.network_test import flag_on, period_sum, rank_until

log = logging.getLogger("analysis.a2_city_hin")
LAYERS = REPO_ROOT / "data" / "manual" / "hin_layers"
TOL = 20.0
DRAWS, SEED = 2000, 0
MODES = {"ped+bike": (["n_ped_ksi", "n_bike_ksi"], ["n_ped_inj", "n_bike_inj"], "pb_tr"),
         "all modes": (["n_ksi"], ["n_inj"], "inj_tr")}


def layer(name):
    return gpd.read_file(LAYERS / name / f"{name}.geojson")


def eb_expected(ids, build, mode_col):
    orig = (M.TRAIN, M.TR_Y)
    M.TRAIN, M.TR_Y = build, build[1] - build[0] + 1
    s = M.load()                                    # fitted on the whole county, as in model.py, then cut to Oakland
    X = M.matrix(s, True)
    y = s[mode_col].values.astype(float)
    expo = (s.miles * M.TR_Y).values
    m = M.fit_glm(X, y, expo)
    rate = np.asarray(np.exp(M.sm.add_constant(X, has_constant="add") @ m.params))
    eb = M.eb_rate(rate, y, s.miles.values, M.nb_alpha(y, rate * expo)) * s.miles.values
    M.TRAIN, M.TR_Y = orig
    return pd.Series(eb, index=s.segment_id.values).reindex(ids).values


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    A = PROCESSED / "analysis"
    seg_all = gpd.read_parquet(A / "segments.parquet").reset_index(drop=True)
    panel = pd.read_parquet(A / "segment_year.parquet")
    oak = (seg_all.place == "Oakland").values
    seg = seg_all[oak].reset_index(drop=True)
    ids = seg.segment_id
    L, aadt = seg.length_m.values, seg.hpms_aadt.fillna(0).values
    key = np.where(seg.name.isna(), "seg" + ids.astype(str), seg.name.astype(str))
    cl = pd.factorize(key)[0]
    n_cl = cl.max() + 1
    rng = np.random.default_rng(SEED)
    CNT = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl) for _ in range(DRAWS)]).astype(np.float32)
    log.info("Oakland: %d segments, %.0f mi", len(seg), L.sum() / 1609.344)

    nets = {"2024": {"ped+bike": flag_on(seg, pd.concat([layer("oakland_hin_2024_ped"), layer("oakland_hin_2024_bike")]), TOL),
                     "all modes": flag_on(seg, layer("oakland_hin_2024_multimodal"), TOL)},
            "2018": {"ped+bike": flag_on(seg, pd.concat([layer("oakland_hin_2018_ped"), layer("oakland_hin_2018_bike")]), TOL),
                     "all modes": flag_on(seg, pd.concat([layer("oakland_hin_2018_ped"), layer("oakland_hin_2018_bike"),
                                                          layer("oakland_hin_2018_mv")]), TOL)}}
    rows = []

    def score_rows(label, masks, yrs, mode, period, ref):
        yv = period_sum(panel, MODES[mode][0], yrs).reindex(ids, fill_value=0).values.astype(float)
        ytot = cluster_sum(cl, n_cl, yv)
        caps = {}
        for name, mask in masks.items():
            yc = cluster_sum(cl, n_cl, np.where(mask, yv, 0))
            caps[name] = (yc.sum() / ytot.sum(), (CNT @ yc) / (CNT @ ytot))
        for name, (pt, d) in caps.items():
            share = L[masks[name]].sum() / L.sum()
            rows.append(dict(hin=label, outcome=mode, period=period, years=f"{yrs[0]}-{yrs[1]}", network=name, length_share=round(float(share), 4),
                             crashes=int(yv.sum()), captured=round(float(pt), 3), captured_ci=ci(d), lift=round(float(pt / share), 2),
                             reference=ref, minus_reference=round(float(pt - caps[ref][0]), 3) if name != ref else np.nan,
                             minus_reference_ci=ci(d - caps[ref][1]) if name != ref else None))

    # Oakland 2024 HIN: built 2017-21, baselines from the same years
    build = (2017, 2021)
    for mode, (ksi_c, inj_c, eb_col) in MODES.items():
        hin = nets["2024"][mode]
        target = L[hin].sum()
        ksi_b = period_sum(panel, ksi_c, build).reindex(ids, fill_value=0).values
        inj_b = period_sum(panel, inj_c, build).reindex(ids, fill_value=0).values
        score = 10 * ksi_b + 5 * np.maximum(inj_b - ksi_b, 0)
        masks = {"official Oakland 2024 HIN": hin,
                 "segment ranking (HIN-style score)": rank_until(score, L, target, aadt),
                 "corridor-smoothed (HIN-style score)": corridor_network(score, L, key, target),
                 "Empirical Bayes (expected injury crashes)": rank_until(eb_expected(ids, build, eb_col), L, target, aadt)}
        for period, yrs in (("out of sample", (2022, 2025)), ("out of sample, final years only", (2022, 2024)), ("in sample (build years)", build)):
            score_rows("Oakland 2024 HIN", masks, yrs, mode, period, "official Oakland 2024 HIN")
        log.info("2024 HIN, %s done", mode)

    # Oakland 2018 HIN: built 2012-16 (before our data); capture over time, plus a 2016-18 history ranking on 2019-25
    for mode, (ksi_c, inj_c, _) in MODES.items():
        hin = nets["2018"][mode]
        target = L[hin].sum()
        for period, yrs in (("2017-25", (2017, 2025)), ("block 1", (2017, 2019)), ("block 2", (2020, 2022)), ("block 3", (2023, 2025))):
            score_rows("Oakland 2018 HIN", {"official Oakland 2018 HIN": hin}, yrs, mode, period, "official Oakland 2018 HIN")
        ksi_b = period_sum(panel, ksi_c, (2016, 2018)).reindex(ids, fill_value=0).values
        inj_b = period_sum(panel, inj_c, (2016, 2018)).reindex(ids, fill_value=0).values
        score = 10 * ksi_b + 5 * np.maximum(inj_b - ksi_b, 0)
        masks = {"official Oakland 2018 HIN": hin, "history ranking built on 2016-18 (more recent data)": rank_until(score, L, target, aadt),
                 "corridor-smoothed history 2016-18": corridor_network(score, L, key, target)}
        score_rows("Oakland 2018 HIN", masks, (2019, 2025), mode, "secondary: vs 2016-18 history", "official Oakland 2018 HIN")
        both = nets["2018"][mode] & nets["2024"][mode]
        rows.append(dict(hin="Oakland 2018 vs 2024", outcome=mode, period="descriptive", network="share of 2018 HIN length also on 2024 HIN",
                         captured=round(float(L[both].sum() / L[nets['2018'][mode]].sum()), 3)))
    out = pd.DataFrame(rows)
    out.to_csv(M.RESULTS / "a2_oakland_hin.csv", index=False)
    pd.set_option("display.width", 260, "display.max_columns", 20, "display.max_colwidth", 45, "display.max_rows", 200)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
