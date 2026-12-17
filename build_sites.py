"""Build docs/sites.geojson: one boundary polygon and one buffered polygon per monitored site.
Boundary comes from OpenStreetMap (landuse=landfill) when a good match exists,
otherwise an approximate circle around the place where satellite heat clusters.
Run by the 'Update site boundaries' GitHub workflow. Needs: pip install shapely"""
import json, math, os, time, urllib.request, urllib.parse
from shapely.geometry import Polygon, Point
from shapely.ops import transform

HERE = os.path.dirname(os.path.abspath(__file__))
BUFFER_M = 450
ENDPOINTS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter", "https://overpass.kumi.systems/api/interpreter"]

def overpass(lat, lon, q=None):
    import subprocess
    q = q or f'[out:json][timeout:60];(way["landuse"="landfill"](around:3500,{lat},{lon});relation["landuse"="landfill"](around:3500,{lat},{lon}););out geom tags;'
    for url in ENDPOINTS:
        for _ in range(2):
            r = subprocess.run(["curl", "-4", "-sS", "--max-time", "90", "-A", "dumpsite-fire-tracker",
                                "--data-urlencode", "data=" + q, url], capture_output=True, text=True)
            try:
                return json.loads(r.stdout)["elements"]
            except Exception:
                print("overpass retry:", url, (r.stderr or r.stdout)[:150].replace("\n", " ")); time.sleep(8)
    return []

def rings(el):
    """closed rings (lon,lat) from a way or from the outer members of a relation"""
    out = []
    geoms = [el["geometry"]] if el["type"] == "way" and "geometry" in el else \
            [m["geometry"] for m in el.get("members", []) if m.get("role") == "outer" and "geometry" in m]
    for g in geoms:
        pts = [(p["lon"], p["lat"]) for p in g]
        if len(pts) >= 4 and pts[0] == pts[-1]:
            out.append(pts)
    return out

def metres_frame(lat0, lon0):
    kx, ky = 111320 * math.cos(math.radians(lat0)), 110574
    fwd = lambda x, y, z=None: ((x - lon0) * kx, (y - lat0) * ky)
    inv = lambda x, y, z=None: (x / kx + lon0, y / ky + lat0)
    return fwd, inv

def feature(site, kind, poly, source):
    return {"type": "Feature", "geometry": json.loads(json.dumps(poly.__geo_interface__)),
            "properties": {"id": site["id"], "name": site["name"], "area": site.get("area", ""),
                           "kind": kind, "monitoring": "active", "boundary_source": source,
                           "note": site.get("note", "")}}

def main():
    cfg = json.load(open(os.path.join(HERE, "sites_config.json")))
    feats, report = [], []
    for s in cfg:
        if s["monitoring"] != "active":
            feats.append({"type": "Feature", "geometry": None, "properties": {
                "id": s["id"], "name": s["name"], "area": s.get("area", ""), "kind": "planned",
                "monitoring": "planned", "boundary_source": "none", "note": s.get("note", "")}})
            continue
        fwd, inv = metres_frame(s["lat"], s["lon"])
        best, source = None, None
        cands = []
        els = []
        if s.get("osm_id"):                       # pinned OSM polygon: cheap, exact query
            t, i = s["osm_id"].split("/")
            els = overpass(0, 0, f'[out:json][timeout:60];{t}({i});out geom tags;')
        if not els:
            els = overpass(s["lat"], s["lon"])
        for el in els:
            for r in rings(el):
                p = Polygon(r)
                if not p.is_valid: p = p.buffer(0)
                pm = transform(fwd, p)
                ha = pm.area / 1e4
                if 3 <= ha <= 800:
                    tags = el.get("tags", {})
                    name = (tags.get("name") or "").lower()
                    named = any(n.lower() in name for n in s.get("osm_name", []))
                    label = f'OpenStreetMap {el["type"]}/{el["id"]}' + (
                        f' ("{tags.get("name")}"' + (f', {tags["operator"]}' if tags.get("operator") else "") + ")"
                        if named else ", unnamed polygon; identification not confirmed")
                    cands.append((0 if named else 1,
                                  0 if pm.contains(Point(0, 0)) else 1,
                                  pm.centroid.distance(Point(0, 0)), p, label, ha))
        if cands:
            cands.sort(key=lambda c: c[:3])
            best, source = cands[0][3], cands[0][4]
            print(s["name"], cands[0][4], round(cands[0][5]), "ha")
        else:
            circle = Point(0, 0).buffer(s["radius_m"], 32)
            best, source = transform(inv, circle), "approximate circle (centred on satellite heat clusters)"
            print(s["name"], "fallback circle")
        buf = transform(inv, transform(fwd, best).buffer(BUFFER_M, 16)).simplify(0.00003)
        feats.append(feature(s, "boundary", best.simplify(0.00001), source))
        feats.append(feature(s, "buffer", buf, source))
    json.dump({"type": "FeatureCollection", "features": feats}, open(os.path.join(HERE, "docs", "sites.geojson"), "w"))

def list_all():
    """print every OSM landfill / waste-disposal polygon in Lagos so a person can pick the right ones"""
    q = '[out:json][timeout:90];(nwr["landuse"="landfill"](6.30,2.60,6.85,4.40);nwr["amenity"="waste_disposal"](6.30,2.60,6.85,4.40););out geom tags;'
    for el in overpass(0, 0, q):
        for r in rings(el):
            p = Polygon(r); fwd, _ = metres_frame(p.centroid.y, p.centroid.x)
            ha = transform(fwd, p).area / 1e4
            t = el.get("tags", {})
            print("LANDFILL", f'{el["type"]}/{el["id"]}', round(p.centroid.y, 4), round(p.centroid.x, 4), round(ha), "ha", t.get("name"), t.get("operator"), t.get("landuse") or t.get("amenity"))

import sys
if "--list" in sys.argv: list_all()
else: main()
