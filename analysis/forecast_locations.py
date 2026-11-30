"""Where the model expects serious crashes next: corridor-level ranking from the saved predictions (public data only).

    python -m analysis.forecast_locations

Input: data/processed/analysis/model_predictions.parquet (analysis/model.py, Empirical Bayes fit on 2016-2025) and segments.
A corridor = all segments with the same street name in the same city. Ranked by expected killed-or-seriously-injured (KSI)
crashes per year per mile, among corridors at least 1 mile long; total expected KSI per year is shown too.
Meant to be registered (OSF) as a forecast for 2026-2028 before any 2026 crash data are available to us.
Output: analysis/results/forecast_corridors.csv
"""
from __future__ import annotations

import geopandas as gpd
import pandas as pd

from alameda_traffic.config import PROCESSED, REPO_ROOT

MIN_MILES = 1.0
TOP = 25


def main():
    p = pd.read_parquet(PROCESSED / "analysis" / "model_predictions.parquet")
    g = gpd.read_parquet(PROCESSED / "analysis" / "segments.parquet")
    s = pd.DataFrame(g.drop(columns="geometry"))[["segment_id", "name", "place", "osm_class", "length_m", "n_ksi_total", "n_ped_ksi_total", "n_bike_ksi_total"]]
    s = s.merge(p, on="segment_id", how="inner", validate="one_to_one")
    s = s[s.name.notna()].copy()
    s["city"] = s.place.fillna("unincorporated")
    s["miles"] = s.length_m / 1609.344
    c = s.groupby(["name", "city"]).agg(miles=("miles", "sum"), segments=("segment_id", "size"),
                                        exp_ksi_per_yr=("ksi_per_yr_eb", "sum"), exp_pb_inj_per_yr=("pb_per_yr_eb", "sum"),
                                        exp_inj_per_yr=("inj_per_yr_eb", "sum"), ksi_2016_25=("n_ksi_total", "sum"),
                                        pb_ksi_2016_25=("n_ped_ksi_total", "sum"))
    c["pb_ksi_2016_25"] += s.groupby(["name", "city"]).n_bike_ksi_total.sum()
    c = c[c.miles >= MIN_MILES].copy()
    c["exp_ksi_per_yr_per_mile"] = c.exp_ksi_per_yr / c.miles
    c["exp_pb_inj_per_yr_per_mile"] = c.exp_pb_inj_per_yr / c.miles
    tot_ksi, tot_miles = s.ksi_per_yr_eb.sum(), s.miles.sum()
    c["share_of_county_exp_ksi"] = c.exp_ksi_per_yr / tot_ksi
    c["share_of_county_miles"] = c.miles / tot_miles
    out = c.sort_values("exp_ksi_per_yr_per_mile", ascending=False).reset_index()
    out.round(4).to_csv(REPO_ROOT / "analysis" / "results" / "forecast_corridors.csv", index=False)
    top = out.head(TOP)
    pd.set_option("display.width", 250, "display.max_columns", 20)
    print(top[["name", "city", "miles", "exp_ksi_per_yr", "exp_ksi_per_yr_per_mile", "exp_pb_inj_per_yr", "ksi_2016_25", "pb_ksi_2016_25"]]
          .round(3).to_string(index=False))
    print(f"\ntop {TOP} corridors: {top.miles.sum():.1f} miles ({top.miles.sum() / tot_miles:.1%} of surface-street miles) carry "
          f"{top.exp_ksi_per_yr.sum():.1f} expected KSI per year ({top.exp_ksi_per_yr.sum() / tot_ksi:.1%} of the county's expected KSI)")
    pb = out.sort_values("exp_pb_inj_per_yr_per_mile", ascending=False).head(10)
    print("\nTop 10 corridors for pedestrian + bicyclist injury crashes per mile:")
    print(pb[["name", "city", "miles", "exp_pb_inj_per_yr", "exp_pb_inj_per_yr_per_mile", "pb_ksi_2016_25"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
