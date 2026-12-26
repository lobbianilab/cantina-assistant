#!/usr/bin/env python3
"""Build wine-tracker/app/static/europe-map.json, the wine region map of the statistics page.

The shapes come from Natural Earth (public domain). wine_regions.AREAS says
which administrative areas form a wine region; after changing it run:

    pip install "shapely>=2.1"
    python3 scripts/build-map.py [folder with an already downloaded source file]
"""
import json
import math
import sys
import urllib.request
from pathlib import Path

import numpy
import shapely
from shapely.geometry import box, shape

APP_DIR = Path(__file__).resolve().parent.parent / "wine-tracker" / "app"
sys.path.insert(0, str(APP_DIR))
from wine_regions import AREAS, COUNTRIES, MAP_FILE  # noqa: E402

SOURCE = "ne_10m_admin_1_states_provinces.geojson"
URL = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/geojson/{SOURCE}"

CENTER = (10.0, 47.0)            # longitude, latitude of the projection centre
KM_PER_UNIT = 5
FRAME = box(-13, 34, 32, 60)     # wine countries are cut here (no Canaries, no Lapland)
SURROUNDINGS = box(-25, 29, 46, 66)
DETAIL = 1.0                     # tolerance of the simplified borders in map units
MIN_ISLAND_KM2 = {"region": 60, "country": 150, "land": 1500}


def project(lon, lat):
    """Lambert azimuthal equal-area projection, y pointing down."""
    lon0, lat0 = map(math.radians, CENTER)
    lon, lat = math.radians(lon) - lon0, math.radians(lat)
    k = math.sqrt(2 / (1 + math.sin(lat0) * math.sin(lat) + math.cos(lat0) * math.cos(lat) * math.cos(lon)))
    k *= 6371 / KM_PER_UNIT
    return (k * math.cos(lat) * math.sin(lon),
            -k * (math.cos(lat0) * math.sin(lat) - math.sin(lat0) * math.cos(lat) * math.cos(lon)))


def unproject(x, y):
    lat0 = math.radians(CENTER[1])
    x, y = x * KM_PER_UNIT / 6371, -y * KM_PER_UNIT / 6371
    rho = math.hypot(x, y) or 1e-9
    c = 2 * math.asin(rho / 2)
    lat = math.asin(math.cos(c) * math.sin(lat0) + y * math.sin(c) * math.cos(lat0) / rho)
    lon = math.atan2(x * math.sin(c), rho * math.cos(lat0) * math.cos(c) - y * math.sin(lat0) * math.sin(c))
    return round(math.degrees(lat), 1), round(CENTER[0] + math.degrees(lon), 1)


def project_shape(geometry):
    return shapely.transform(geometry, lambda points: numpy.array([project(x, y) for x, y in points]))


def without_islets(geometry, min_km2):
    parts = list(getattr(geometry, "geoms", [geometry]))
    parts = [p for p in parts if p.geom_type == "Polygon"]
    kept = [p for p in parts if p.area * KM_PER_UNIT ** 2 >= min_km2] or [max(parts, key=lambda p: p.area)]
    # Holes are islets too: gaps left between simplified neighbours
    holes = [[h for h in p.interiors if shapely.Polygon(h).area * KM_PER_UNIT ** 2 >= min_km2] for p in kept]
    return shapely.MultiPolygon([shapely.Polygon(p.exterior, h) for p, h in zip(kept, holes)])


def path(geometry):
    def ring(coords):
        points = [(round(x, 1), round(y, 1)) for x, y in coords[:-1]]
        steps = [f"{b[0] - a[0]:.1f},{b[1] - a[1]:.1f}" for a, b in zip(points, points[1:]) if a != b]
        return f"M{points[0][0]},{points[0][1]}l{' '.join(steps)}z".replace(".0,", ",").replace(".0 ", " ")

    return "".join(ring(list(r.coords)) for p in geometry.geoms for r in [p.exterior, *p.interiors])


def place(geometry):
    largest = max(geometry.geoms, key=lambda p: p.area)
    center = shapely.maximum_inscribed_circle(largest).coords[0]
    lat, lon = unproject(*center)
    x0, y0, x1, y1 = geometry.bounds
    return {"d": path(geometry), "x": round(center[0], 1), "y": round(center[1], 1), "lat": lat, "lon": lon,
            "box": [round(x0, 1), round(y0, 1), round(x1 - x0, 1), round(y1 - y0, 1)]}


def load_source():
    if len(sys.argv) > 1:
        return json.loads((Path(sys.argv[1]) / SOURCE).read_text(encoding="utf-8"))
    with urllib.request.urlopen(URL, timeout=300) as response:
        return json.load(response)


def main():
    region_of = {f"{pid[:2]}-{code}": pid for pid, (_, codes, _) in AREAS.items() for code in codes.split()}
    split = {pid[:2] for pid in AREAS}
    mapped = {code for code, country in COUNTRIES.items() if isinstance(country, str)}

    groups, missing = {}, set(region_of)
    for feature in load_source()["features"]:
        code, area = feature["properties"]["iso_a2"], feature["properties"]["iso_3166_2"]
        if feature["properties"]["admin"] == "Kosovo":
            code = "XK"
        frame = FRAME if code in mapped else SURROUNDINGS
        geometry = shapely.make_valid(shape(feature["geometry"])).intersection(frame)
        if geometry.is_empty:
            continue
        missing.discard(area)
        if code in split:
            key = region_of.get(area, f"{code}/rest")  # "/rest": areas without a wine region
        else:
            key = code if code in mapped else "land"
        groups.setdefault(key, []).append(geometry)
    if missing:
        raise SystemExit(f"Areas not found: {sorted(missing)}")

    keys = list(groups)
    shapes = [project_shape(shapely.set_precision(shapely.union_all(groups[k]), 0.0001)) for k in keys]
    # Simplifies shared borders only once, so that neighbours still fit together
    shapes = {
        k: without_islets(s, MIN_ISLAND_KM2["land" if k == "land" else "region" if k[:2] in split else "country"])
        for k, s in zip(keys, shapely.coverage_simplify(shapes, DETAIL))
    }

    places = {k: place(shapes[k]) for k in sorted(keys) if k != "land" and "/" not in k}
    for code in sorted(split):
        parts = [s for k, s in shapes.items() if k[:2] == code]
        places[code] = place(without_islets(shapely.union_all(parts, grid_size=0.01), MIN_ISLAND_KM2["region"]))
    if not set(AREAS) | mapped <= set(places):
        raise SystemExit(f"Without a shape: {sorted((set(AREAS) | mapped) - set(places))}")

    data = json.dumps({"land": path(shapes["land"]), "places": places}, separators=(",", ":"))
    Path(MAP_FILE).write_text(data, encoding="utf-8", newline="\n")
    print(f"{Path(MAP_FILE).name}: {len(places)} places, {len(data)} bytes")


if __name__ == "__main__":
    main()
