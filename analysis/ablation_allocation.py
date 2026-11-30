"""EXPLORATORY allocation ablations (docs/ADDENDUM_ABLATIONS.md, Analysis 4; written before running).

    python -m analysis.ablation_allocation

2022 split as allocate_bootstrap.py. Strategies: optimised on model EB, on model without EB, on raw history.
Scenarios: base; one treatment type's CRF or cost changed relative to the others; training window 3/5/7 years.
Output: analysis/results/ablation_allocation.csv (ratios vs raw-history optimisation, street-resampled 95% intervals)
"""
from __future__ import annotations

import copy
import logging

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.optimize import Bounds, LinearConstraint, milp

import analysis.sm_compat as sm  # was statsmodels.api; see sm_compat.py
import analysis.allocate as A
import analysis.model as M

log = logging.getLogger("analysis.ablation_allocation")
DRAWS = 2000
TIME_LIMITS = (600, 1800)   # seconds; allocate.solve uses 120 and silently returns "fund nothing" if no plan is found


def solve(c: pd.DataFrame, budget: float, objective: str):
    """Same knapsack as allocate.solve (no equity floor), but never silently empty: retry with a longer limit, else stop."""
    n = len(c)
    seg = pd.factorize(c.row)[0]
    A_ = sp.vstack([sp.csr_matrix(c.cost.values[None, :]),
                    sp.csr_matrix((np.ones(n), (seg, np.arange(n))), shape=(seg.max() + 1, n))]).tocsr()
    lo, hi = [-np.inf] * (seg.max() + 2), [budget] + [1.0] * (seg.max() + 1)
    for tl in TIME_LIMITS:
        res = milp(c=-c[objective].values, constraints=LinearConstraint(A_, lo, hi), integrality=np.ones(n), bounds=Bounds(0, 1),
                   options={"time_limit": tl, "mip_rel_gap": 1e-4})
        if res.x is not None:
            return np.round(res.x).astype(bool), int(res.status), float(getattr(res, "mip_gap", np.nan))
        log.warning("no plan found within %ss (status %s: %s); retrying", tl, res.status, res.message)
    raise RuntimeError(f"knapsack found no plan at budget {budget:,.0f} within {TIME_LIMITS[-1]}s")
BASE_T = copy.deepcopy(A.TREATMENTS)
SCENARIOS = {
    "base": {},
    "road-diet CRF x0.5": {"R14": ("crf", 0.5)},
    "road-diet CRF x1.5": {"R14": ("crf", 1.5)},
    "crossing CRFs x0.5": {"R38PB": ("crf", 0.5), "R37PB": ("crf", 0.5)},
    "crossing CRFs x1.5": {"R38PB": ("crf", 1.5), "R37PB": ("crf", 1.5)},
    "road-diet cost x0.5": {"R14": ("cost", 0.5)},
    "road-diet cost x2": {"R14": ("cost", 2.0)},
}
WINDOWS = {"7 yr (2016-22)": (2016, 2022), "5 yr (2018-22)": (2018, 2022), "3 yr (2020-22)": (2020, 2022)}


def expectations(s):
    miles = s.miles.values
    Xc = M.matrix(s, True)
    eb, mod = {}, {}
    for o in ("inj", "ksi", "pb"):
        y = s[f"{o}_tr"].values.astype(float)
        expo = miles * M.TR_Y
        m = M.fit_glm(Xc, y, expo)
        rate = np.asarray(np.exp(sm.add_constant(Xc, has_constant="add") @ m.params))
        eb[o] = M.eb_rate(rate, y, miles, M.nb_alpha(y, rate * expo)) * miles
        mod[o] = rate * miles
    return {"optimised: model (EB)": A.expected(s, "eb", eb["ksi"], eb["inj"], eb["pb"]),
            "optimised: model, no EB": A.expected(s, "m", mod["ksi"], mod["inj"], mod["pb"]),
            "optimised: raw past crashes": A.expected(s, "h", s.ksi_tr.values / M.TR_Y, s.inj_tr.values / M.TR_Y, s.pb_tr.values / M.TR_Y)}


def run(s, scenario, mods, window, rng):
    A.TREATMENTS = copy.deepcopy(BASE_T)
    for t in A.TREATMENTS:
        if t["id"] in mods:
            k, f = mods[t["id"]]
            t[k] *= f
    elig = A.eligibility(s)
    ex = expectations(s)
    cands = {k: A.candidates(s, elig, e, 1.0) for k, e in ex.items()}
    ref = cands["optimised: raw past crashes"]
    crf = ref.t.map({t["id"]: t["crf"] for t in A.TREATMENTS}).values
    tgt = ref.t.map({t["id"]: t["target"] for t in A.TREATMENTS}).values
    val = crf * np.where(tgt == "all", s.ksi_te.values[ref.row.values], s.pbksi_te.values[ref.row.values]) / M.TE_Y
    key = np.where(s.name.isna(), "seg" + s.segment_id.astype(str), s.street.astype(str) + "|" + s.city.astype(str))
    cl = pd.factorize(key)[0]
    n_cl = cl.max() + 1
    cc = cl[ref.row.values]
    W = np.vstack([np.bincount(rng.integers(0, n_cl, n_cl), minlength=n_cl)[cc].astype(float) for _ in range(DRAWS)])
    rows = []
    for B in A.BUDGETS:
        sol = {k: solve(c, B, "ksi_avoided") for k, c in cands.items()}
        sel = {k: v[0].astype(float) for k, v in sol.items()}
        solver = "; ".join(f"{k.split(': ')[1]}: status {v[1]}, gap {v[2]:.1e}" for k, v in sol.items())
        point = {k: float((v * val).sum()) for k, v in sel.items()}
        draws = {k: W @ (v * val) for k, v in sel.items()}
        base = draws["optimised: raw past crashes"]
        mix = pd.Series(ref.t.values[sel["optimised: model (EB)"].astype(bool)]).value_counts().to_dict()
        for k in ("optimised: model (EB)", "optimised: model, no EB"):
            r = draws[k] / np.where(base > 0, base, np.nan)
            lo, hi = np.nanpercentile(r, [2.5, 97.5])
            rows.append(dict(scenario=scenario, window=window, budget=B, strategy=k,
                             realised_ksi_avoided_per_yr=round(point[k], 3),
                             raw_history_ksi_avoided_per_yr=round(point["optimised: raw past crashes"], 3),
                             ratio_vs_raw_history=round(point[k] / point["optimised: raw past crashes"], 3),
                             ci_low=round(lo, 3), ci_high=round(hi, 3), eb_treatment_mix=str(mix), solver=solver))
        r = draws["optimised: model (EB)"] / np.where(draws["optimised: model, no EB"] > 0, draws["optimised: model, no EB"], np.nan)
        lo, hi = np.nanpercentile(r, [2.5, 97.5])
        rows.append(dict(scenario=scenario, window=window, budget=B, strategy="EB / no EB",
                         ratio_vs_raw_history=np.nan,
                         eb_over_noeb=round(point["optimised: model (EB)"] / point["optimised: model, no EB"], 3)
                         if point["optimised: model, no EB"] > 0 else np.nan,
                         ci_low=round(lo, 3), ci_high=round(hi, 3), solver=solver))
        log.info("%s | %s | $%.0fM done", scenario, window, B / 1e6)
    return rows


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    rng = np.random.default_rng(0)
    rows = []
    s = M.load()
    out = M.RESULTS / "ablation_allocation.csv"
    for sc, mods in SCENARIOS.items():
        rows += run(s, sc, mods, "7 yr (2016-22)", rng)
        pd.DataFrame(rows).to_csv(out, index=False)          # saved after every scenario
    orig = (M.TRAIN, M.TR_Y)
    for w, win in list(WINDOWS.items())[1:]:
        M.TRAIN, M.TR_Y = win, win[1] - win[0] + 1
        rows += run(M.load(), "base", {}, w, rng)
        pd.DataFrame(rows).to_csv(out, index=False)
    M.TRAIN, M.TR_Y = orig
    A.TREATMENTS = BASE_T
    res = pd.DataFrame(rows)
    res.to_csv(M.RESULTS / "ablation_allocation.csv", index=False)
    pd.set_option("display.width", 250, "display.max_columns", 20, "display.max_rows", 300)
    print(res.drop(columns=["eb_treatment_mix"]).to_string(index=False))


if __name__ == "__main__":
    main()
