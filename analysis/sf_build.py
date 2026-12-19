"""Addendum 6 (San Francisco), step 2: street segments, street features and the crash panel, with the Alameda code and rules.

    python -m analysis.sf_build

Same steps as network.py, segments.py and features.py, without schools, health sites, census tracts, jobs and bikeway projects:
the San Francisco model uses street features only (docs/ADDENDUM_6_SAN_FRANCISCO.md). Inputs the model does not use are left
empty so that analysis/model.py load() can read the files unchanged.
Writes segments, segment_features, segment_year and crash_segment to data/sf/processed/analysis/.
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("ALAMEDA_DATA_DIR", str(Path(__file__).resolve().parents[1] / "data" / "sf"))

import logging  # noqa: E402

import geopandas as gpd  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shapely  # noqa: E402

from alameda_traffic.config import PROCESSED, out_dir  # noqa: E402
from alameda_traffic.geocode import PROJ  # noqa: E402
from analysis import features as F  # noqa: E402
from analysis.network import build_network  # noqa: E402
from analysis.segments import ASSIGN_M, NEAR_M, YEARS, make_segments, mid, nearest_attrs, within_counts  # noqa: E402

log = logging.getLogger("analysis.sf_build")
SEVERE = {"Fatal", "Injury (Severe)"}
KNOWN = SEVERE | {"Injury (Other Visible)", "Injury (Complaint of Pain)"}
UNUSED_SEG = ["school_enroll_400m", "school_dist_m", "hospital_dist_m", "snf_400m", "pop_density_km2", "ces_pctl", "epc"]
UNUSED_FEAT = ["jobs_density_km2", "walk_share", "bike_share", "transit_share", "zero_veh_share", "median_income", "poverty_share"]


def street_segments(edges, nodes) -> gpd.GeoDataFrame:
    seg = make_segments(edges)
    m = mid(seg)
    o = nearest_attrs(m, edges, ["highway", "lanes"], 25, "osm_").rename(columns={"highway": "osm_class", "lanes": "osm_lanes"})
    seg = seg.join(o[["osm_class", "osm_lanes"]], on="segment_id")

    h = gpd.read_file(PROCESSED / "hpms" / "hpms_2024.geojson").to_crs(PROJ)
    for c in ("aadt", "through_lanes", "f_system"):
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h = h[h.f_system.between(3, 6) & (h.aadt > 0)].copy()
    h["through_lanes"] = h.through_lanes.replace(0, np.nan)
    hp = nearest_attrs(m, h, ["aadt", "through_lanes"], 20, "hpms_").rename(columns={"aadt": "hpms_aadt", "through_lanes": "hpms_lanes"})
    seg = seg.join(hp[["hpms_aadt", "hpms_lanes"]], on="segment_id")

    pi, _ = shapely.STRtree(nodes[nodes.street_count >= 3].geometry.values).query(seg.geometry.values, predicate="dwithin", distance=8)
    seg["n_intersections"] = pd.Series(1, index=pi).groupby(level=0).sum().reindex(range(len(seg)), fill_value=0).values
    ends = pd.concat([gpd.GeoDataFrame({"segment_id": seg.segment_id, "geometry": seg.geometry.apply(lambda g, i=i: shapely.Point(g.coords[i]))}, crs=PROJ)
                      for i in (0, -1)])
    ej = gpd.sjoin_nearest(ends, nodes[["n_signals", "geometry"]], max_distance=15, how="left").groupby("segment_id")["n_signals"].sum()
    seg["end_signals"] = ej.reindex(seg.segment_id).values

    pois = gpd.read_file(PROCESSED / "osm" / "pois.geojson").to_crs(PROJ)
    seg["bus_stops_400m"] = within_counts(m, pois[pois["highway"] == "bus_stop"], NEAR_M)["n"].values
    seg["place"], seg["bike_projects"] = "San Francisco", 0
    for c in UNUSED_SEG:
        seg[c] = np.nan
    return seg


def street_features(seg) -> pd.DataFrame:
    out = pd.DataFrame({"segment_id": seg.segment_id.values})
    j = gpd.sjoin_nearest(mid(seg), F.osm_ways(), max_distance=25, how="left", distance_col="d")
    j = j.sort_values("d").drop_duplicates("segment_id").set_index("segment_id").reindex(out.segment_id)
    for c in ("sidewalk_known", "sidewalk_yes", "bike_known", "bike_lane", "bike_shared"):
        out[c] = j[c].fillna(False).astype(int).values
    ctl = gpd.read_file(PROCESSED / "osm" / "traffic_control.geojson").to_crs(PROJ)
    ctl = ctl[ctl.geom_type == "Point"]
    cr = ctl[(ctl.highway == "crossing") | ctl.crossing.notna()]
    out["n_crossings"] = F.count_near(seg, cr, 12)
    out["n_marked_crossings"] = F.count_near(seg, cr[cr.crossing.isin(F.MARKED)], 12)
    out["n_calming"] = F.count_near(seg, ctl[ctl.traffic_calming.notna()], 12)
    for c in UNUSED_FEAT:
        out[c] = np.nan
    return out


def crash_panel(seg) -> tuple[pd.DataFrame, pd.DataFrame]:
    c = pd.read_csv(PROCESSED / "sf" / "crashes.csv", dtype={"unique_id": str})
    log.info("crashes read: %d; by severity %s", len(c), c.collision_severity.value_counts(dropna=False).to_dict())
    c = c[c.accident_year.between(YEARS[0], YEARS[-1])].drop_duplicates("unique_id")
    bad = ~c.collision_severity.isin(KNOWN) | c.tb_latitude.isna() | c.tb_longitude.isna()
    log.info("dropped, no known severity or no coordinates: %d", bad.sum())
    c = c[~bad]
    grp = c.dph_col_grp_description.fillna("")
    c = c.assign(ksi=c.collision_severity.isin(SEVERE), ped=grp.str.contains("Pedestrian"), bike=grp.str.contains("Bicycle"))
    pts = gpd.GeoDataFrame(c[["unique_id", "accident_year", "ksi", "ped", "bike"]], geometry=gpd.points_from_xy(c.tb_longitude, c.tb_latitude), crs=4326).to_crs(PROJ)
    cs = gpd.sjoin_nearest(pts, seg[["segment_id", "geometry"]], max_distance=ASSIGN_M, how="left", distance_col="assign_m")
    cs = cs.sort_values(["assign_m", "segment_id"]).drop_duplicates("unique_id")
    log.info("crashes within %d m of a segment: %.4f (median %.1f m)", ASSIGN_M, cs.segment_id.notna().mean(), cs.assign_m.median())
    cs = cs[cs.segment_id.notna()].assign(segment_id=lambda d: d.segment_id.astype(int), year=lambda d: d.accident_year.astype(int), n_inj=1)
    for k, f in (("ksi", cs.ksi), ("ped_inj", cs.ped), ("bike_inj", cs.bike), ("ped_ksi", cs.ped & cs.ksi), ("bike_ksi", cs.bike & cs.ksi)):
        cs[f"n_{k}"] = f.astype(int)
    cols = ["n_inj", "n_ksi", "n_ped_inj", "n_bike_inj", "n_ped_ksi", "n_bike_ksi"]
    full = pd.MultiIndex.from_product([seg.segment_id, YEARS], names=["segment_id", "year"])
    return cs[["unique_id", "segment_id", "assign_m"]], cs.groupby(["segment_id", "year"])[cols].sum().reindex(full, fill_value=0).reset_index()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    A = out_dir(PROCESSED, "analysis")
    seg = street_segments(*build_network())
    log.info("%d segments, %.0f miles", len(seg), seg.length_m.sum() / 1609.344)
    street_features(seg).to_parquet(A / "segment_features.parquet", index=False)
    seg.to_parquet(A / "segments.parquet")
    cs, panel = crash_panel(seg)
    cs.to_parquet(A / "crash_segment.parquet", index=False)
    panel.to_parquet(A / "segment_year.parquet", index=False)
    print(f"{len(seg):,} segments; traffic volume on {seg.hpms_aadt.notna().mean():.3f}, lanes on {seg.hpms_lanes.fillna(seg.osm_lanes).notna().mean():.3f}; "
          f"injury crashes {int(panel.n_inj.sum()):,}, KSI {int(panel.n_ksi.sum()):,}; "
          f"segments with a KSI crash {(panel.groupby('segment_id').n_ksi.sum() > 0).mean():.3f}")


if __name__ == "__main__":
    main()
