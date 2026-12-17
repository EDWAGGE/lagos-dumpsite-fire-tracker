"""Shared helpers: load site polygons and test whether a point is inside one."""
import json, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
SATS = {"VIIRS_SNPP": "SNPP", "VIIRS_NOAA20": "NOAA-20", "VIIRS_NOAA21": "NOAA-21"}

def inside(lon, lat, ring):
    c = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
            c = not c
        j = i
    return c

def load_sites():
    """active sites as dicts: id, name, bbox, rings (buffered polygon rings, lon/lat)"""
    g = json.load(open(os.path.join(HERE, "docs", "sites.geojson")))
    out = []
    for f in g["features"]:
        p = f["properties"]
        if p["kind"] != "buffer" or not f["geometry"]:
            continue
        geom = f["geometry"]
        polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
        rings = [poly[0] for poly in polys]
        xs = [x for r in rings for x, _ in r]; ys = [y for r in rings for _, y in r]
        out.append({"id": p["id"], "name": p["name"], "rings": rings,
                    "bbox": (min(xs), min(ys), max(xs), max(ys))})
    return out

def match(sites, lat, lon):
    for s in sites:
        x0, y0, x1, y1 = s["bbox"]
        if x0 <= lon <= x1 and y0 <= lat <= y1 and any(inside(lon, lat, r) for r in s["rings"]):
            return s
    return None

def sat_name(source):
    for k, v in SATS.items():
        if source.startswith(k):
            return v
    return source
