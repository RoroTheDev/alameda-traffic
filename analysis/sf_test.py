"""Addendum 6 (San Francisco), step 3: do the Alameda County findings hold in another city? Design and verdict rules fixed before any
San Francisco crash record was downloaded (docs/ADDENDUM_6_SAN_FRANCISCO.md).

    python -m analysis.sf_test                                                     # THE TEST (run once)
    python -m analysis.sf_test --rehearse full --tag x --out DIR                   # Alameda data, paper's model and budgets: must give the paper's numbers
    python -m analysis.sf_test --rehearse street --tag y --out DIR                 # Alameda data, San Francisco's smaller model and budget rule

Output: analysis/results/sf_plans.csv, sf_ratios.csv, sf_screening.csv, sf_hin.csv, sf_verdict.txt (aggregates only).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

REHEARSE = "--rehearse" in sys.argv
if not REHEARSE:
    os.environ.setdefault("ALAMEDA_DATA_DIR", str(Path(__file__).resolve().parents[1] / "data" / "sf"))

import argparse  # noqa: E402
import logging  # noqa: E402

import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import analysis.allocate as A  # noqa: E402
import analysis.model as M  # noqa: E402
from alameda_traffic.config import PROCESSED  # noqa: E402
from analysis.a2_rolling_hin import corridor_network  # noqa: E402
from analysis.a2_top import STRATS, ci, cluster_sum, clusters  # noqa: E402
from analysis.a4_all_injury_plans import SPLITS  # noqa: E402
from analysis.a5_eb_all_injuries import draws, eb_injuries  # noqa: E402
from analysis.ablation_allocation import expectations  # noqa: E402
from analysis.network_test import flag_on, period_sum, rank_until  # noqa: E402

log = logging.getLogger("analysis.sf_test")
PLANS = ["raw KSI", "EB KSI", "all-injury", "EB all-injury"]
PAIRS = [("all-injury", "raw KSI"), ("EB all-injury", "raw KSI"), ("EB KSI", "raw KSI"), ("EB all-injury", "all-injury"), ("EB all-injury", "EB KSI")]
STREET_NUM = ["log_aadt", "lanes", "n_intersections", "end_signals", "log_crossings", "log_marked", "calming", "log_bus"]
STREET_FLAGS = ["aadt_missing", "lanes_missing", "sidewalk_known", "sidewalk_yes", "bike_known", "bike_lane", "bike_shared"]
# the Alameda budgets ($1M, $5M, $15M, $50M) as shares of the cost of the dearest option on every eligible segment ($245.7M there)
BUDGET_SHARES = {"B1": 0.0041, "B2": 0.0203, "B3": 0.0610, "B4": 0.2035}
LARGE = ("B3", "B4")
HIN_BUILD, HIN_TEST = (2017, 2021), (2022, 2025)


def street_only():
    M.NUM, M.FLAGS = STREET_NUM, STREET_FLAGS
    matrix = M.matrix
    M.matrix = lambda s, city: matrix(s, False)          # one city: no city terms


def budgets(s, elig) -> dict[str, float]:
    one = np.ones(len(s))
    c = A.candidates(s, elig, {t: dict(ksi=one, other=one) for t in ("all", "pb")})
    total = c.groupby("row").cost.max().sum()
    log.info("options %s on %d segments; dearest option per segment adds up to $%.1fM", c.t.value_counts().to_dict(), c.row.nunique(), total / 1e6)
    return {k: v * total for k, v in BUDGET_SHARES.items()}


def build_plans(fixed_budgets):
    data, jobs = {}, {}
    for tr, te in SPLITS:
        M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = tr, tr[1] - tr[0] + 1, te, te[1] - te[0] + 1
        s = M.load()
        A.PB_KSI_SHARE = s.pbksi_tr.sum() / s.pb_tr.sum()                  # training years only (see docs/CORRECTION_2026-12-18.md)
        ex, elig = expectations(s), A.eligibility(s)
        ksi, inj, pb = (s[f"{o}_tr"].values / M.TR_Y for o in ("ksi", "inj", "pb"))
        share, ebk, ebi = ksi.sum() / inj.sum(), ex[STRATS["Empirical Bayes"]], eb_injuries(s)
        exps = {"raw KSI": ex[STRATS["raw history"]], "EB KSI": ebk, "all-injury": A.expected(s, "h", inj * share, inj, pb),
                "EB all-injury": A.expected(s, "x", ebi * share, ebi, ebk["pb"]["ksi"] / A.PB_KSI_SHARE)}
        name = f"{tr[0]}-{tr[1]} / {te[0]}-{te[1]}"
        B = fixed_budgets or budgets(s, elig)
        cand = {k: A.candidates(s, elig, exps[k], 1.0) for k in PLANS}
        data[name] = dict(s=s, cand=cand, B=B, score={"raw KSI": ksi, "EB KSI": ebk["all"]["ksi"], "all-injury": inj, "EB all-injury": ebi},
                          past=dict(all=ksi, pb=pb * A.PB_KSI_SHARE), fut=dict(all=s.ksi_te.values / M.TE_Y, pb=s.pbksi_te.values / M.TE_Y))
        log.info("%s: KSI %d then %d; injuries %d then %d", name, s.ksi_tr.sum(), s.ksi_te.sum(), s.inj_tr.sum(), s.inj_te.sum())
        jobs.update({(name, k, b): (c, v, "ksi_avoided") for k, c in cand.items() for b, v in B.items()})
    log.info("%d knapsacks to solve", len(jobs))
    plan = A.solve_many(jobs, workers=12)
    log.info("solved")
    return data, plan


def score_plans(data, plan):
    crf_of, tgt_of = ({t["id"]: t[f] for t in A.TREATMENTS} for f in ("crf", "target"))
    plans, ratios = [], []
    for name, d in data.items():
        cl = clusters(d["s"])
        n, every = cl.max() + 1, np.arange(len(cl))
        C = draws(n).astype(np.float32)
        both = lambda v: np.concatenate([[v.sum()], C @ v.astype(np.float32)])          # point estimate first, then the draws
        trend = {t: both(cluster_sum(cl[every], n, d["fut"][t])) / both(cluster_sum(cl[every], n, d["past"][t])) for t in ("all", "pb")}
        for b, budget in d["B"].items():
            got = {}
            for k, c in d["cand"].items():
                ch, r, tgt, crf = plan[name, k, b], c.row.values, c.t.map(tgt_of).values, c.t.map(crf_of).values
                g = {t: both(cluster_sum(cl[r], n, np.where(ch & (tgt == t), crf * d["fut"][t][r], 0))) for t in ("all", "pb")}
                got[k] = g["all"] + g["pb"]
                net = (g["all"] / trend["all"] + g["pb"] / trend["pb"]) / both(cluster_sum(cl[r], n, np.where(ch, c.ksi_avoided.values, 0)))
                plans.append(dict(split=name, budget=b, dollars=round(budget), plan=k, options=int(ch.sum()), ksi_avoided_per_yr=round(float(got[k][0]), 3),
                                  delivered_over_promised=round(float(net[0]), 3), ci_low=ci(net[1:])[0], ci_high=ci(net[1:])[1]))
            for x, y in PAIRS:
                r = got[x] / np.where(got[y] > 0, got[y], np.nan)
                ratios.append(dict(split=name, budget=b, comparison=f"{x} / {y}", ratio=round(float(r[0]), 3), ci_low=ci(r[1:])[0], ci_high=ci(r[1:])[1]))
    return pd.DataFrame(plans), pd.DataFrame(ratios)


def screening(d):
    s, cl = d["s"], clusters(d["s"])
    n, miles, y, rows = cl.max() + 1, s.miles.values, s.ksi_te.values.astype(float), []
    C = draws(n)
    tail = s.ksi_tr.values == 0
    tc = cluster_sum(cl, n, np.where(tail, y, 0))
    yt = cluster_sum(cl, n, y)
    rows.append(dict(where="tail", top_share_of_length=round(float(miles[tail].sum() / miles.sum()), 3), ranking="share of later KSI crashes in the tail",
                     captured=round(float(tc.sum() / yt.sum()), 3), ci_low=ci((C @ tc) / (C @ yt))[0], ci_high=ci((C @ tc) / (C @ yt))[1]))
    for where, idx in (("all segments", np.arange(len(s))), ("tail", np.flatnonzero(tail))):
        mi, tot = miles[idx], cluster_sum(cl[idx], n, y[idx])
        for f in (0.05, 0.10):
            for k in PLANS:
                if where == "tail" and k == "raw KSI":
                    continue
                tie = -s.inj_tr.values[idx] / mi if k == "raw KSI" else np.zeros(len(idx))
                order = np.lexsort((tie, -d["score"][k][idx] / mi))
                m = np.zeros(len(idx), bool)
                m[order[: int(np.searchsorted(np.cumsum(mi[order]), f * mi.sum())) + 1]] = True
                yc = cluster_sum(cl[idx], n, np.where(m, y[idx], 0))
                dr = (C @ yc) / (C @ tot)
                rows.append(dict(where=where, top_share_of_length=f, ranking=k, captured=round(float(yc.sum() / tot.sum()), 3), ci_low=ci(dr)[0], ci_high=ci(dr)[1]))
    return pd.DataFrame(rows)


def hin_test(path):
    seg = gpd.read_parquet(PROCESSED / "analysis" / "segments.parquet").reset_index(drop=True)
    panel = pd.read_parquet(PROCESSED / "analysis" / "segment_year.parquet")
    M.TRAIN, M.TR_Y, M.TEST, M.TE_Y = HIN_BUILD, HIN_BUILD[1] - HIN_BUILD[0] + 1, HIN_TEST, HIN_TEST[1] - HIN_TEST[0] + 1
    s = M.load()
    L, aadt, cl = seg.length_m.values, seg.hpms_aadt.fillna(0).values, clusters(s)
    n, C = cl.max() + 1, draws(cl.max() + 1)
    get = lambda c, yrs: period_sum(panel, [c], yrs).reindex(seg.segment_id, fill_value=0).values.astype(float)
    ksi, inj, y = get("n_ksi", HIN_BUILD), get("n_inj", HIN_BUILD), get("n_ksi", HIN_TEST)
    layer = gpd.read_file(path)
    hin = flag_on(seg, layer, 20.0)
    target, score, ref = L[hin].sum(), 10 * ksi + 5 * np.maximum(inj - ksi, 0), "official 2022 HIN"
    masks = {ref: hin, "corridor-smoothed (HIN-style score)": corridor_network(score, L, s.street.values, target),
             "segment ranking (HIN-style score)": rank_until(score, L, target, aadt), "segment ranking (KSI only)": rank_until(ksi, L, target, aadt),
             "EB all-injury": rank_until(eb_injuries(s), L, target, aadt)}
    tot, caps, rows = cluster_sum(cl, n, y), {}, []
    for k, m in masks.items():
        yc = cluster_sum(cl, n, np.where(m, y, 0))
        caps[k] = (yc.sum() / tot.sum(), (C @ yc) / (C @ tot))
    for k, (pt, dr) in caps.items():
        diff = ci(dr - caps[ref][1]) if k != ref else (np.nan, np.nan)
        rows.append(dict(network=k, length_share=round(float(L[masks[k]].sum() / L.sum()), 4), crashes=int(y.sum()), captured=round(float(pt), 3), ci_low=ci(dr)[0],
                         ci_high=ci(dr)[1], minus_hin=round(float(pt - caps[ref][0]), 3), minus_hin_low=diff[0], minus_hin_high=diff[1]))
    return pd.DataFrame(rows)


def verdict(plans, ratios) -> str:
    lines = []
    for label, comp in (("S1 all-injury / raw KSI", "all-injury / raw KSI"), ("S2 EB all-injury / raw KSI", "EB all-injury / raw KSI")):
        r = ratios[(ratios.comparison == comp) & ratios.budget.isin(LARGE)]
        v = "HOLDS" if (r.ci_low > 1).all() else "SAME DIRECTION, NOT CONFIRMED" if (r.ratio > 1).all() else "DOES NOT HOLD"
        lines.append(f"{label}: {v} ({(r.ci_low > 1).sum()} of {len(r)} intervals above 1; ratios {r.ratio.min():.2f} to {r.ratio.max():.2f})")
    p = plans[plans.budget.isin(LARGE)]
    raw, new = p[p.plan == "raw KSI"], p[p.plan == "EB all-injury"]
    gap = np.abs(1 - new.delivered_over_promised.values) < np.abs(1 - raw.delivered_over_promised.values)
    ok = (raw.ci_high < 1).all() and gap.all()
    lines.append(f"S3 raw KSI plans over-promise and EB all-injury plans come closer: {'HOLDS' if ok else 'DOES NOT HOLD'} "
                 f"(raw {raw.delivered_over_promised.min():.2f} to {raw.delivered_over_promised.max():.2f}, {(raw.ci_high < 1).sum()} of {len(raw)} intervals below 1; "
                 f"EB all-injury {new.delivered_over_promised.min():.2f} to {new.delivered_over_promised.max():.2f}, closer in {gap.sum()} of {len(gap)})")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rehearse", choices=["full", "street"])
    ap.add_argument("--tag", default="sf")
    ap.add_argument("--out", default=str(M.RESULTS))
    ap.add_argument("--hin", default=str(PROCESSED / "sf" / "hin_2022.geojson"))
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    if a.rehearse != "full":
        street_only()
    fixed = dict(zip(BUDGET_SHARES, A.BUDGETS)) if a.rehearse == "full" else None
    data, plan = build_plans(fixed)
    plans, ratios = score_plans(data, plan)
    out = {"plans": plans, "ratios": ratios, "screening": screening(data[list(data)[-1]]), "hin": hin_test(a.hin)}
    pd.set_option("display.width", 220, "display.max_columns", 20, "display.max_rows", 200)
    for k, t in out.items():
        t.to_csv(Path(a.out) / f"{a.tag}_{k}.csv", index=False)
        print(f"\n== {k}\n{t.to_string(index=False)}")
    v = verdict(plans, ratios)
    (Path(a.out) / f"{a.tag}_verdict.txt").write_text(v + "\n", encoding="utf-8")
    print("\n" + v)


if __name__ == "__main__":
    main()
