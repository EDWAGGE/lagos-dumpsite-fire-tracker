"""One-off: load NASA's fire archive (VIIRS) for the dumpsites into docs/fires.json.
Original code. Run through the 'Load fire history' GitHub workflow."""
import csv, io, json, os, sys, time, datetime as dt, urllib.request
from fetch_fires import metres, BOX, BUFFER_M, HERE, OUT

KEY = os.environ["FIRMS_KEY"]
SOURCES = [("VIIRS_SNPP_SP", dt.date(2015, 1, 1)), ("VIIRS_NOAA20_SP", dt.date(2018, 1, 1)),
           ("VIIRS_SNPP_NRT", dt.date.today() - dt.timedelta(days=120)),
           ("VIIRS_NOAA20_NRT", dt.date.today() - dt.timedelta(days=120)),
           ("VIIRS_NOAA21_NRT", dt.date.today() - dt.timedelta(days=120))]
sites = json.load(open(os.path.join(HERE, "sites.json")))
history = [h for h in (json.load(open(OUT)) if os.path.exists(OUT) else []) if not h.get("historical")]
seen = {h["id"] for h in history}
diag = {s["name"]: {} for s in sites}
failed = []
for source, start in SOURCES:
    d, got, ok = start, 0, 0
    while d <= dt.date.today():
        url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{KEY}/{source}/{BOX}/5/{d}"
        text = None
        for attempt in range(5):
            try:
                text = urllib.request.urlopen(url, timeout=120).read().decode(); break
            except Exception as e:
                time.sleep(8)
        if text is None or not text.startswith("latitude"):
            failed.append((source, str(d), (text or "no response")[:80]))
        else:
            ok += 1
            for r in csv.DictReader(io.StringIO(text)):
                lat, lon = float(r["latitude"]), float(r["longitude"])
                for s in sites:
                    m = metres(lat, lon, s["lat"], s["lon"])
                    if m <= 3000 and not r["confidence"].lower().startswith("l"):
                        cell = f"{round(lat,3)},{round(lon,3)}"
                        diag[s["name"]][cell] = diag[s["name"]].get(cell, 0) + 1
                    if m <= s["radius_m"] + BUFFER_M:
                        if r["confidence"].lower().startswith("l"): break
                        fid = f'{r["acq_date"]}-{r["acq_time"]}-{lat:.4f}-{lon:.4f}'
                        if fid not in seen:
                            seen.add(fid); got += 1
                            history.append({"id": fid, "site": s["name"], "lat": lat, "lon": lon,
                                "date": r["acq_date"], "time": r["acq_time"],
                                "frp": float(r.get("frp") or 0), "confidence": r["confidence"],
                                "historical": True})
                        break
        d += dt.timedelta(days=5)
        time.sleep(0.15)
    print(f"{source}: {ok} windows ok, {got} detections on dumpsites", flush=True)
history.sort(key=lambda h: (h["date"], h["time"]))
json.dump(history, open(OUT, "w"), indent=0)
os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
top = {k: sorted(v.items(), key=lambda x: -x[1])[:12] for k, v in diag.items()}
json.dump({"failed": failed[:50], "n_failed": len(failed), "hotspot_clusters_within_3km": top},
          open(os.path.join(HERE, "data", "diagnostics.json"), "w"), indent=1)
sp = os.path.join(HERE, "docs", "status.json")
st = json.load(open(sp)) if os.path.exists(sp) else {}
st["history_from"] = min([h["date"] for h in history] + ["2015-01-01"]) if history else "2015-01-01"
st["tracking_since"] = st["history_from"]
json.dump(st, open(sp, "w"))
print("total records", len(history), "failed windows", len(failed))
