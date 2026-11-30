"""Addendum 2, T4 (exploratory, design committed before running): seed stability and Cheng & Washington consistency tests.

    python -m analysis.a2_robustness

Seeds: GBM refit with random_state 0-9 (temporal holdout); top-5% / top-10% capture for GBM + city and EB (GBM + city).
Consistency: rank on 2016-19 and on 2020-22 separately (raw KSI history, raw all-injury history, EB GLM + city for KSI);
method consistency = overlap of the two top-5%-of-length sets; mean rank difference over the first period's top set;
site consistency = share of 2020-22 KSI on the 2016-19 top set.
Outputs: analysis/results/a2_seeds.csv, analysis/results/a2_consistency.csv
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor

import analysis.model as M

log = logging.getLogger("analysis.a2_robustness")
SEEDS = range(10)
PERIODS = {"2016-19": (2016, 2019), "2020-22": (2020, 2022)}


def gbm_with_seed(seed):
    def fit(X, y, expo):
        m = HistGradientBoostingRegressor(loss="poisson", learning_rate=0.05, max_iter=300, max_leaf_nodes=12, min_samples_leaf=60,
                                          l2_regularization=2.0, random_state=seed)
        return m.fit(X, y / expo, sample_weight=expo)
    return fit


def seeds():
    s = M.load()
    allm = np.ones(len(s), bool)
    rows = []
    orig = M.fit_gbm
    for seed in SEEDS:
        M.fit_gbm = gbm_with_seed(seed)
        pred, sev, alpha = M.run_experiment(s, f"seed {seed}", [(allm, allm)])
        res, _ = M.evaluate(s, pred, sev, alpha, "temporal")
        r = res[res.method.isin(["GBM + city", "EB (GBM + city)"]) & res.outcome.isin(["KSI crashes", "ped+bike KSI"])]
        for _, x in r.iterrows():
            rows.append(dict(seed=seed, outcome=x.outcome, method=x.method, top5=x.captured_top5pct_length, top10=x.captured_top10pct_length))
    M.fit_gbm = orig
    d = pd.DataFrame(rows)
    d.to_csv(M.RESULTS / "a2_seeds.csv", index=False)
    summ = d.groupby(["outcome", "method"]).agg(top5_mean=("top5", "mean"), top5_min=("top5", "min"), top5_max=("top5", "max"),
                                                 top10_mean=("top10", "mean"), top10_min=("top10", "min"), top10_max=("top10", "max")).round(3)
    print(summ.to_string())
    return summ


def top_order(score, tie):
    return np.lexsort((-tie, -score))


def consistency():
    orig = (M.TRAIN, M.TR_Y)
    rank, topset, frames = {}, {}, {}
    for pname, yrs in PERIODS.items():
        M.TRAIN, M.TR_Y = yrs, yrs[1] - yrs[0] + 1
        s = M.load()
        frames[pname] = s
        miles = s.miles.values
        tie = s.inj_tr.values / (miles * M.TR_Y)
        X = M.matrix(s, True)
        y = s.ksi_tr.values.astype(float)
        expo = miles * M.TR_Y
        m = M.fit_glm(X, y, expo)
        rate = np.asarray(np.exp(M.sm.add_constant(X, has_constant="add") @ m.params))
        eb = M.eb_rate(rate, y, miles, M.nb_alpha(y, rate * expo))
        for method, score in (("raw KSI history", y / expo), ("raw all-injury history", tie), ("Empirical Bayes (KSI)", eb)):
            order = top_order(score, tie if method != "raw all-injury history" else np.zeros(len(score)))
            r = np.empty(len(order), int)
            r[order] = np.arange(1, len(order) + 1)
            k = int(np.searchsorted(np.cumsum(miles[order]), 0.05 * miles.sum())) + 1
            rank[(pname, method)] = r
            topset[(pname, method)] = set(order[:k])
    M.TRAIN, M.TR_Y = orig
    s1, s2 = frames["2016-19"], frames["2020-22"]
    assert (s1.segment_id.values == s2.segment_id.values).all()
    y2 = s2.ksi_tr.values.astype(float)
    rows = []
    for method in ("raw KSI history", "raw all-injury history", "Empirical Bayes (KSI)"):
        a, b = topset[("2016-19", method)], topset[("2020-22", method)]
        ia = np.array(sorted(a))
        rows.append(dict(method=method, top_set_segments=len(a), method_consistency_overlap=round(len(a & b) / len(a), 3),
                         mean_rank_difference=round(float(np.abs(rank[("2016-19", method)][ia] - rank[("2020-22", method)][ia]).mean()), 1),
                         site_consistency_share_of_2020_22_KSI=round(float(y2[ia].sum() / y2.sum()), 3)))
    d = pd.DataFrame(rows)
    d.to_csv(M.RESULTS / "a2_consistency.csv", index=False)
    print(d.to_string(index=False))
    return d


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    pd.set_option("display.width", 250, "display.max_columns", 20)
    consistency()
    seeds()


if __name__ == "__main__":
    main()
