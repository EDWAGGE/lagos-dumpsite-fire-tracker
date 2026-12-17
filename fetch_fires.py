"""Download NASA satellite fire spots for Lagos, keep those on monitored dumpsites,
save them to docs/fires.json, and send Telegram alerts for new ones.
Original code. Idea credit: Bakoteh Fire Watch (The Gambia)."""
import csv, io, json, os, sys, datetime, urllib.request, urllib.parse
from geo import load_sites, match, sat_name, HERE

BOX = "2.70,6.35,4.35,6.70"          # west,south,east,north = Lagos
SOURCES = ["VIIRS_NOAA20_NRT", "VIIRS_SNPP_NRT", "VIIRS_NOAA21_NRT"]
OUT = os.path.join(HERE, "docs", "fires.json")

def download(key, source, days=3):
    url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{key}/{source}/{BOX}/{days}"
    with urllib.request.urlopen(url, timeout=90) as r:
        text = r.read().decode()
    return list(csv.DictReader(io.StringIO(text))) if text.startswith("latitude") else []

def telegram(text):
    token, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT")
    if not token or not chat:
        print("No Telegram set up, would send:", text); return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
    urllib.request.urlopen(f"https://api.telegram.org/bot{token}/sendMessage", data, timeout=30)

def main():
    sites = load_sites()
    history = json.load(open(OUT)) if os.path.exists(OUT) else []
    seen = {h["id"] for h in history}
    if len(sys.argv) > 1:                      # test mode: read a CSV file
        rows = [(r, "VIIRS_SNPP_NRT") for r in csv.DictReader(open(sys.argv[1]))]
    else:
        key = os.environ["FIRMS_KEY"]; rows = []
        for s in SOURCES:
            try: rows += [(r, s) for r in download(key, s)]
            except Exception as e: print("source failed:", s, e)
    new = []
    for r, source in rows:
        if r.get("confidence", "n").lower().startswith("l"):
            continue                           # skip low-confidence spots
        lat, lon = float(r["latitude"]), float(r["longitude"])
        s = match(sites, lat, lon)
        if not s: continue
        fid = f'{r["acq_date"]}-{r["acq_time"]}-{lat:.4f}-{lon:.4f}'
        if fid in seen: continue
        seen.add(fid)
        new.append({"id": fid, "site": s["name"], "lat": lat, "lon": lon,
                    "date": r["acq_date"], "time": r["acq_time"], "sat": sat_name(source),
                    "frp": float(r.get("frp") or 0), "confidence": r.get("confidence", "")})
    history += new
    json.dump(history, open(OUT, "w"), indent=0)
    sp = os.path.join(HERE, "docs", "status.json")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="minutes")
    st = json.load(open(sp)) if os.path.exists(sp) else {}
    st["updated"] = now
    st.setdefault("history_from", now[:10])
    json.dump(st, open(sp, "w"))
    for site in sorted({n["site"] for n in new}):
        n = [x for x in new if x["site"] == site]
        telegram(f"🔥 Satellite heat detected at {site}: {len(n)} new detection(s), latest {n[-1]['date']}. "
                 f"Details: https://edwagge.github.io/lagos-dumpsite-fire-tracker/")
    if os.getenv("TEST_ALERT") == "true":
        telegram("✅ Test message from the Lagos Dumpsite Fire Tracker. Alerts are working.")
    print(f"{len(new)} new fire spots on dumpsites")

if __name__ == "__main__":
    main()
