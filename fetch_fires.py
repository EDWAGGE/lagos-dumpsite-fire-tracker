"""Download NASA satellite fire spots for Lagos, keep those on dumpsites,
save them to docs/fires.json, and send Telegram alerts for new ones.
Original code. Idea credit: Bakoteh Fire Watch (The Gambia)."""
import csv, io, json, math, os, sys, datetime, urllib.request, urllib.parse

BOX = "2.70,6.35,4.35,6.70"          # west,south,east,north = Lagos
SOURCES = ["VIIRS_NOAA20_NRT", "VIIRS_SNPP_NRT"]
BUFFER_M = 450                        # extra margin around each dumpsite
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "docs", "fires.json")

def metres(lat1, lon1, lat2, lon2):
    p = math.pi / 180
    a = (math.sin((lat2-lat1)*p/2)**2 +
         math.cos(lat1*p)*math.cos(lat2*p)*math.sin((lon2-lon1)*p/2)**2)
    return 12742000 * math.asin(math.sqrt(a))

def download(key, source, days=3):
    url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/{BOX}/{days}"
    with urllib.request.urlopen(url, timeout=60) as r:
        return list(csv.DictReader(io.StringIO(r.read().decode())))

def telegram(text):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT")
    if not token or not chat:
        print("No Telegram set up, would send:", text); return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30)

def main():
    sites = json.load(open(os.path.join(HERE, "sites.json")))
    history = json.load(open(OUT)) if os.path.exists(OUT) else []
    seen = {h["id"] for h in history}
    if len(sys.argv) > 1:                      # test mode: read a CSV file
        rows = list(csv.DictReader(open(sys.argv[1])))
    else:
        key = os.environ["FIRMS_KEY"]
        rows = [r for s in SOURCES for r in download(key, s)]
    new = []
    for r in rows:
        if r.get("confidence", "n").lower().startswith("l"):
            continue                           # skip low-confidence spots
        lat, lon = float(r["latitude"]), float(r["longitude"])
        for s in sites:
            if metres(lat, lon, s["lat"], s["lon"]) <= s["radius_m"] + BUFFER_M:
                fid = f'{r["acq_date"]}-{r["acq_time"]}-{lat:.4f}-{lon:.4f}'
                if fid not in seen:
                    seen.add(fid)
                    new.append({"id": fid, "site": s["name"], "lat": lat, "lon": lon,
                                "date": r["acq_date"], "time": r["acq_time"],
                                "frp": float(r.get("frp") or 0),
                                "confidence": r.get("confidence", "")})
                break
    history += new
    json.dump(history, open(OUT, "w"), indent=1)
    sp = os.path.join(HERE, "docs", "status.json")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    start = json.load(open(sp)).get("tracking_since", now[:10]) if os.path.exists(sp) else now[:10]
    json.dump({"updated": now, "tracking_since": start}, open(sp, "w"))
    for site in sorted({n["site"] for n in new}):
        n = [x for x in new if x["site"] == site]
        telegram(f"🔥 Satellite fire spot at {site} dumpsite: {len(n)} new detection(s), "
                 f"latest {n[-1]['date']}. Map: see the tracker website.")
    if os.getenv("TEST_ALERT") == "true":
        telegram("✅ Test message from the Lagos Dumpsite Fire Tracker. Alerts are working.")
    print(f"{len(new)} new fire spots on dumpsites")

if __name__ == "__main__":
    main()
