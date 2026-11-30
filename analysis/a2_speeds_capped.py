"""Addendum 2, T5 (post hoc, labelled): Q3 spatial row rerun with a penalised Poisson model.

    python -m analysis.a2_speeds_capped

The registered Q3 spatial row (analysis/partb_speeds.py) blew up numerically: an unpenalised Poisson GLM extrapolated to
huge rates in held-out cells. This reruns the same comparison (same matched segments, same folds, same bootstrap seed) with
an L2-penalised Poisson (scikit-learn PoissonRegressor, alpha = 1e-3, standardised features, exposure as weight).
partb_speeds.py is not changed; it is imported with its statsmodels.api import pointed at analysis/sm_compat.py
(Windows Smart App Control blocks statsmodels.api's time-series extensions on this machine; same GLM classes).
Only the spatial rows are the post-hoc result; the temporal rows are printed for comparison with the registered ones.
Output: analysis/results/a2_speeds_capped.csv
"""
from __future__ import annotations

import logging
import sys

import numpy as np
from sklearn.linear_model import PoissonRegressor
from sklearn.preprocessing import StandardScaler

import analysis.sm_compat

sys.modules.setdefault("statsmodels.api", analysis.sm_compat)
import analysis.partb_speeds as Q  # noqa: E402
from analysis.model import TE_Y, TR_Y, load, matrix  # noqa: E402

log = logging.getLogger("analysis.a2_speeds_capped")


def fit_rate_penalised(X, y, expo, Xnew):
    sc = StandardScaler().fit(X)
    m = PoissonRegressor(alpha=1e-3, max_iter=1000).fit(sc.transform(X), y / expo, sample_weight=expo)
    return m.predict(sc.transform(Xnew))


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    s = Q.attach_speed(load(), "PM")
    matched = s.cls.isin(Q.ARTERIAL) & s.speed.notna()
    sub = s[matched].reset_index(drop=True)
    Q.fit_rate = fit_rate_penalised
    res = Q.compare(matrix(sub, True), sub.speed.values, sub.ksi_tr.values.astype(float), sub.ksi_te.values.astype(float),
                    sub.miles.values, TR_Y, TE_Y, sub.cell.values, sub.street.values, np.random.default_rng(20260516))
    res.insert(0, "model", "L2-penalised Poisson (post hoc)")
    res.to_csv(Q.RESULTS / "a2_speeds_capped.csv", index=False)
    import pandas as pd
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_colwidth", 80)
    print(res.to_string(index=False))


if __name__ == "__main__":
    main()
