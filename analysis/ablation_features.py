"""EXPLORATORY prediction ablations (docs/ADDENDUM_ABLATIONS.md, Analysis 3; written before running).

    python -m analysis.ablation_features

Feature-group drops, training window 3/5/7 years, EB vs no shrinkage, and a top-N-segments metric.
Outputs: analysis/results/ablation_features_metrics.csv, analysis/results/ablation_features_boot.csv
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold

import analysis.model as M
from analysis.ablation_volume import deviance, top_mask

log = logging.getLogger("analysis.ablation_features")
GROUPS = {
    "road design": ["lanes", "lanes_missing", "n_intersections", "end_signals", "log_crossings", "log_marked", "calming"],
    "road class": ["__cls__"],
    "traffic volume": ["log_aadt", "aadt_missing"],
    "destinations": ["log_school_enroll", "log_school_dist", "log_hospital_dist", "snf_400m", "log_bus"],
    "neighbourhood": ["log_density", "log_jobs", "ces", "epc_i", "walk_share", "bike_share", "transit_share", "zero_veh_share",
                      "log_income", "poverty_share"],
    "ped/bike facility tags": ["sidewalk_known", "sidewalk_yes", "bike_known", "bike_lane", "bike_shared", "oakland_bike"],
    "city": ["__city__"],
}
WINDOWS = {"7 yr (2016-22)": (2016, 2022), "5 yr (2018-22)": (2018, 2022), "3 yr (2020-22)": (2020, 2022)}
FOCUS = ["GLM + city", "GBM + city", "EB (GLM + city)", "EB (GBM + city)", "history (own past crashes)", "road class only"]
TOPN = (100, 500)
N_BOOT, SEED = 1000, 0
_ORIG_MATRIX = M.matrix


def make_matrix(drop: set[str]):
    def matrix(s, city):
        cols = [c for c in M.NUM + M.FLAGS if c not in drop]
        X = s[cols].astype(float).copy()
        if "__cls__" not in drop:
            X = pd.concat([X, pd.get_dummies(s.cls, prefix="cls", dtype=float).drop(columns="cls_residential", errors="ignore")], axis=1)
        if city and "__city__" not in drop:
            X = pd.concat([X, pd.get_dummies(s.city, prefix="city", dtype=float).drop(columns="city_other", errors="ignore")], axis=1)
        return X
    return matrix


def topn(score, y, n, tie):
    order = np.lexsort((-tie, -score))
    return float(y[order[:n]].sum() / max(y.sum(), 1))


def run_variant(s, name, evals):
    out = {}
    for lab, folds in evals.items():
        pred, sev, alpha = M.run_experiment(s, f"{name} / {lab}", folds)
        res, store = M.evaluate(s, pred, sev, alpha, lab)
        out[lab] = (res, store)
    return out


def folds_for(s):
    n = len(s)
    allm = np.ones(n, bool)
    f = []
    for tr_i, te_i in GroupKFold(n_splits=5).split(np.zeros(n), groups=s.cell.values):
        trm, tem = np.zeros(n, bool), np.zeros(n, bool)
        trm[tr_i], tem[te_i] = True, True
        f.append((trm, tem))
    return {"temporal": [(allm, allm)], "spatial + temporal": f}


def summarise(s, variant, family, res, store, lab):
    miles, tie = s.miles.values, (s.inj_tr / (s.miles * M.TR_Y)).values
    oc = {"injury crashes": "inj", "KSI crashes": "ksi", "ped+bike KSI": "pb"}
    res = res[res.method.isin(FOCUS)].copy()
    res["outcome"] = res.outcome.map(oc)
    rows = []
    for _, r in res.iterrows():
        score, y = store[(r.outcome, r.method)]
        d = dict(family=family, variant=variant, evaluation=lab, outcome=r.outcome, method=r.method,
                 top5pct_length=r.captured_top5pct_length, top10pct_length=r.captured_top10pct_length, spearman=r.spearman)
        for n in TOPN:
            d[f"top{n}_segments"] = round(topn(score, y, n, tie), 3)
        if r.method in ("GLM + city", "GBM + city"):
            d["poisson_deviance"] = round(deviance(score, y, miles), 1)
        rows.append(d)
    return rows


def paired(s, sa, sb, y, W, label_a, label_b, family, lab, outcome, method):
    miles, tie = s.miles.values, (s.inj_tr / (s.miles * M.TR_Y)).values
    rows = []
    tot = W @ y
    for f in M.FRACS:
        ma, mb = top_mask(sa, miles, tie, f), top_mask(sb, miles, tie, f)
        d = (W @ (y * mb) - W @ (y * ma)) / tot
        lo, hi = np.percentile(d, [2.5, 97.5])
        rows.append(dict(family=family, evaluation=lab, outcome=outcome, method=method, A=label_a, B=label_b,
                         metric=f"captured top {int(f * 100)}% of length", B_minus_A=round(((y * mb).sum() - (y * ma).sum()) / y.sum(), 4),
                         ci_low=round(lo, 4), ci_high=round(hi, 4)))
    return rows


def weights(s):
    street = pd.factorize(s.street)[0]
    ns = street.max() + 1
    rng = np.random.default_rng(SEED)
    return np.stack([np.bincount(rng.integers(0, ns, ns), minlength=ns)[street].astype(float) for _ in range(N_BOOT)])


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    s = M.load()
    evals = folds_for(s)
    W = weights(s)
    metrics, boot = [], []

    # --- feature groups -----------------------------------------------------------------------
    stores = {}
    for v, drop in [("full", set())] + [(f"drop {g}", set(c)) for g, c in GROUPS.items()]:
        M.matrix = make_matrix(drop)
        out = run_variant(s, v, evals)
        for lab, (res, store) in out.items():
            metrics += summarise(s, v, "feature groups", res, store, lab)
            stores[(v, lab)] = store
    M.matrix = _ORIG_MATRIX
    for (v, lab), store in stores.items():
        if v == "full":
            continue
        for outcome in ("ksi", "pb"):
            for method in ("EB (GBM + city)", "GBM + city"):
                sa, y = stores[("full", lab)][(outcome, method)]
                sb, _ = store[(outcome, method)]
                boot += paired(s, sa, sb, y, W, "full", v, "feature groups", lab, outcome, method)

    # --- shrinkage: EB vs no EB vs history (full model) -------------------------------------------
    for lab in evals:
        st = stores[("full", lab)]
        for outcome in ("ksi", "pb"):
            eb, y = st[(outcome, "EB (GBM + city)")]
            for other in ("GBM + city", "history (own past crashes)"):
                boot += paired(s, st[(outcome, other)][0], eb, y, W, other, "EB (GBM + city)", "shrinkage", lab, outcome, "-")

    # --- training window ---------------------------------------------------------------------------
    orig = (M.TRAIN, M.TR_Y)
    wstores = {}
    for v, win in WINDOWS.items():
        M.TRAIN, M.TR_Y = win, win[1] - win[0] + 1
        sw = M.load()
        out = run_variant(sw, v, folds_for(sw))
        for lab, (res, store) in out.items():
            metrics += summarise(sw, v, "training window", res, store, lab)
            wstores[(v, lab)] = store
    M.TRAIN, M.TR_Y = orig
    for lab in evals:
        for v in list(WINDOWS)[1:]:
            for outcome in ("ksi", "pb"):
                for method in ("EB (GBM + city)", "GBM + city", "history (own past crashes)"):
                    sa, y = wstores[(list(WINDOWS)[0], lab)][(outcome, method)]
                    sb, _ = wstores[(v, lab)][(outcome, method)]
                    boot += paired(s, sa, sb, y, W, list(WINDOWS)[0], v, "training window", lab, outcome, method)

    met, bt = pd.DataFrame(metrics), pd.DataFrame(boot)
    met.to_csv(M.RESULTS / "ablation_features_metrics.csv", index=False)
    bt.to_csv(M.RESULTS / "ablation_features_boot.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_rows", 500)
    for fam in ("feature groups", "training window"):
        x = met[(met.family == fam) & (met.evaluation == "temporal") & (met.outcome.isin(["ksi", "pb"]))
                & met.method.isin(["EB (GBM + city)", "GBM + city", "history (own past crashes)"])]
        print(f"\n=== {fam}, temporal ===")
        print(x.drop(columns=["family", "evaluation"]).to_string(index=False))
    print("\n=== paired differences (B - A) ===")
    print(bt[bt.metric == "captured top 5% of length"].to_string(index=False))


if __name__ == "__main__":
    main()
