"""Addendum 6 (San Francisco), step 1: download the public inputs into data/sf/ (git-ignored).

    python -m analysis.sf_fetch --streets      # OpenStreetMap streets, crossings, bus stops; federal traffic volumes
    python -m analysis.sf_fetch --crashes      # police-reported injury crashes 2016-25 and the 2022 High Injury Network

Run --crashes only after the design (docs/ADDENDUM_6_SAN_FRANCISCO.md) is registered and the code is tagged.
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("ALAMEDA_DATA_DIR", str(Path(__file__).resolve().parents[1] / "data" / "sf"))

import argparse  # noqa: E402
import logging  # noqa: E402

from alameda_traffic import arcgis  # noqa: E402
from alameda_traffic.config import PROCESSED, out_dir  # noqa: E402
from alameda_traffic.http import download  # noqa: E402
from alameda_traffic.provenance import log_pull  # noqa: E402
from alameda_traffic.sources import osm  # noqa: E402

log = logging.getLogger("analysis.sf_fetch")
BBOX = (-122.52, 37.70, -122.35, 37.84)
OSM_AREA = "area(id:3600111968)->.a;"                    # relation 111968 = San Francisco
HPMS = "https://geo.dot.gov/server/rest/services/Hosted/HPMS_FULL_CA_2024/FeatureServer/0"
CRASHES = "https://data.sf.gov/resource/ubvf-ztfx.csv"     # Traffic Crashes Resulting in Injury (public domain, PDDL)
HIN = "https://data.sf.gov/resource/8vtn-qytr.geojson"     # 2022 High Injury Network (no licence stated: never redistributed)
COLS = ["unique_id", "accident_year", "collision_severity", "dph_col_grp_description", "tb_latitude", "tb_longitude", "geocode_source", "juris", "data_as_of"]


def streets():
    osm.BBOX, osm.AREA = BBOX, OSM_AREA
    tiled = osm._tiled
    osm._tiled = lambda q, nx, ny, label: tiled(q, 2, 2, label)
    osm.highways()
    osm._features(osm.CONTROL, "out tags geom", "traffic_control", "SF traffic-control features")
    osm._features(['node["highway"="bus_stop"]'], "out tags center", "pois", "SF bus stops")
    fc = arcgis.query_all(HPMS, "1=1", bbox=BBOX, out_fields="aadt,through_lanes,speed_limit,f_system")
    dest = arcgis.save_geojson(fc, out_dir(PROCESSED, "hpms") / "hpms_2024.geojson")
    log_pull("hpms", "HPMS 2024 (San Francisco box)", url=HPMS, out_path=dest, rows_out=len(fc["features"]))


def crashes():
    d = out_dir(PROCESSED, "sf")
    r = download(CRASHES, d / "crashes.csv", params={"$select": ",".join(COLS), "$where": "accident_year>='2016' and accident_year<='2025'",
                                                     "$order": "unique_id", "$limit": "200000"})
    log_pull("datasf", "Traffic Crashes Resulting in Injury 2016-2025", url=CRASHES, out_path=r["path"], sha256=r["sha256"], nbytes=r["bytes"])
    r = download(HIN, d / "hin_2022.geojson", params={"$limit": "50000"})
    log_pull("datasf", "2022 High Injury Network", url=HIN, out_path=r["path"], sha256=r["sha256"], nbytes=r["bytes"])


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s", datefmt="%H:%M:%S")
    ap = argparse.ArgumentParser()
    ap.add_argument("--streets", action="store_true")
    ap.add_argument("--crashes", action="store_true")
    a = ap.parse_args()
    if a.streets:
        streets()
    if a.crashes:
        crashes()
