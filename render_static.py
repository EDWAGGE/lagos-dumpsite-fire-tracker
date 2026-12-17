"""Build everything the website serves from the saved data:
docs/index.html (pre-rendered, readable without JavaScript), docs/detections.json and
docs/summary.json (used by the map and panels), docs/fires.csv and one CSV per site."""
import csv, datetime as dt, html, json, os
from geo import inside

HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda *p: os.path.join(HERE, "docs", *p)
UTC, WAT = dt.timezone.utc, dt.timezone(dt.timedelta(hours=1))
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CONF = {"h": "High", "n": "Nominal", "l": "Low"}
URL = "https://edwagge.github.io/lagos-dumpsite-fire-tracker/"
e = html.escape


def load(p, default):
    return json.load(open(p)) if os.path.exists(p) else default


def dstr(d):
    return f"{d.day} {MON[d.month - 1]} {d.year}"


fires = load(D("fires.json"), [])
status = load(D("status.json"), {})
cfg = load(os.path.join(HERE, "sites_config.json"), [])
geo = load(D("sites.geojson"), {"features": []})

# ---- geometry per site ----
src, centre, core = {}, {}, {}
for f in geo["features"]:
    p = f["properties"]
    if p["kind"] == "planned" or not f["geometry"]:
        continue
    src[p["id"]] = p["boundary_source"]
    if p["kind"] == "boundary":
        g = f["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        core[p["id"]] = [poly[0] for poly in polys]
        ring = polys[0][0]
        centre[p["id"]] = (sum(q[1] for q in ring) / len(ring), sum(q[0] for q in ring) / len(ring))
approx = {i for i, s in src.items() if s.startswith("approximate")}
name2id = {c["name"]: c["id"] for c in cfg}

# ---- enrich detections ----
for f in fires:
    t = dt.datetime.strptime(f["date"] + f["time"].zfill(4), "%Y-%m-%d%H%M").replace(tzinfo=UTC)
    f["_utc"], f["_wat"] = t, t.astimezone(WAT)
    f["_day"] = f["_wat"].date()
    f["_sid"] = name2id.get(f["site"], "")
    f["sat"] = f.get("sat", "VIIRS")
    f["_pass"] = "Night" if not 6 <= f["_wat"].hour < 18 else "Day"
    f["_conf"] = CONF.get(str(f.get("confidence", "")).lower()[:1], str(f.get("confidence", "")))
    if f["_sid"] in approx:
        f["_zone"] = "Approx. boundary"
    elif any(inside(f["lon"], f["lat"], r) for r in core.get(f["_sid"], [])):
        f["_zone"] = "Inside polygon"
    else:
        f["_zone"] = "Buffer zone"
fires.sort(key=lambda f: f["_utc"], reverse=True)

upd = dt.datetime.fromisoformat(status["updated"]).astimezone(WAT) if status.get("updated") else None
now = upd or dt.datetime.now(WAT)
today = now.date()
hist_from = dt.date.fromisoformat(status["history_from"]) if status.get("history_from") else today
failed = status.get("failed_windows", 0)


def mstart(d, back):
    y, m = d.year, d.month - back
    while m < 1:
        m += 12; y -= 1
    return dt.date(y, m, 1)


months12 = [mstart(today, 11 - i) for i in range(12)]
years = list(range(hist_from.year, today.year + 1))
STATUS_LABEL = {"active": "Active", "closed": "Closed", "rehabilitating": "Rehabilitating"}

# ---- per-site summary ----
sites = []
for c in cfg:
    st = c.get("status") or {}
    sourced = st.get("state") in STATUS_LABEL and st.get("source")
    s = {"id": c["id"], "name": c["name"], "area": c.get("area", ""), "monitoring": c["monitoring"],
         "status": STATUS_LABEL[st["state"]] if sourced else "Not verified",
         "status_as_of": dstr(dt.date.fromisoformat(st["as_of"])) if sourced and st.get("as_of") else None,
         "status_source": st.get("source") if sourced else None,
         "status_note": st.get("note"), "status_note_source": st.get("note_source"),
         "note": c.get("note", ""), "boundary_source": src.get(c["id"], "No boundary yet"),
         "centre": [round(x, 5) for x in centre[c["id"]]] if c["id"] in centre else None,
         "csv": f"fires-{c['id']}.csv"}
    mine = [f for f in fires if f["_sid"] == c["id"]]
    days = {f["_day"] for f in mine}
    s.update({
        "detections": len(mine), "fire_days": len(days),
        "fire_days_12m": len([d for d in days if d >= months12[0]]),
        "fire_days_30d": len([d for d in days if (today - d).days < 30]),
        "night": len([f for f in mine if f["_pass"] == "Night"]),
        "day": len([f for f in mine if f["_pass"] == "Day"]),
        "inside": len([f for f in mine if f["_zone"] == "Inside polygon"]),
        "buffer": len([f for f in mine if f["_zone"] == "Buffer zone"]),
        "last": dstr(max(days)) if days else None,
        "monthly": [[f"{MON[m.month - 1]} {m.year}", len({d for d in days if d.year == m.year and d.month == m.month})] for m in months12],
        "yearly": [[str(y), len({d for d in days if d.year == y})] for y in years],
    })
    sites.append(s)
    with open(D(s["csv"]), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["datetime_wat", "datetime_utc", "site", "pass", "zone", "satellite", "confidence", "frp_mw", "lat", "lon"])
        for f in mine:
            w.writerow([f["_wat"].strftime("%Y-%m-%d %H:%M"), f["_utc"].strftime("%Y-%m-%d %H:%M"), f["site"], f["_pass"],
                        f["_zone"], f["sat"], f["_conf"], f["frp"], f"{f['lat']:.5f}", f"{f['lon']:.5f}"])

active = [s for s in sites if s["monitoring"] == "active"]
last = fires[0] if fires else None
ago = (today - last["_day"]).days if last else None
last_night = next((f for f in fires if f["_pass"] == "Night"), None)

# ---- data files for the browser ----
det = [{"id": f["id"], "wat": f["_wat"].strftime("%Y-%m-%d %H:%M"), "utc": f["_utc"].strftime("%Y-%m-%dT%H:%MZ"),
        "date": f["_day"].isoformat(), "site": f["site"], "sid": f["_sid"], "sat": f["sat"], "pass": f["_pass"],
        "zone": f["_zone"], "conf": f["_conf"], "frp": f["frp"], "lat": round(f["lat"], 5), "lon": round(f["lon"], 5)}
       for f in fires]
json.dump(det, open(D("detections.json"), "w"), separators=(",", ":"))
json.dump({"today": today.isoformat(), "updated": now.isoformat(timespec="minutes") if upd else None,
           "history_from": hist_from.isoformat(), "sites": sites}, open(D("summary.json"), "w"), separators=(",", ":"))

with open(D("fires.csv"), "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["datetime_wat", "datetime_utc", "site", "pass", "zone", "satellite", "confidence", "frp_mw", "lat", "lon"])
    for f in fires:
        w.writerow([f["_wat"].strftime("%Y-%m-%d %H:%M"), f["_utc"].strftime("%Y-%m-%d %H:%M"), f["site"], f["_pass"],
                    f["_zone"], f["sat"], f["_conf"], f["frp"], f"{f['lat']:.5f}", f"{f['lon']:.5f}"])

# ---- pre-rendered HTML pieces ----
asof = f"{now.day} {MON[now.month - 1]} {now.year}, {now:%H:%M} WAT" if upd else "pending"
lastdet = f"{dstr(last['_day'])} · {last['site']} · {ago} days ago" if last else "none on record"


def night_note(s):
    n, t = s["night"], s["detections"]
    if not t:
        return "No detections on record."
    base = f"{n} of {t} detections at night"
    if n / t >= 0.6:
        return base + ". Strong sign of waste burning."
    if n == 0:
        return base + ". All daytime, so some may be bush or farm burning nearby."
    return base + ". Mixed day and night activity."


def confirmed(s):
    return '("' in s["boundary_source"]


# headline summary
if last and ago is not None:
    if ago <= 30:
        h = f"Satellites detected heat at {last['site']} {ago} day{'s' if ago != 1 else ''} ago"
    else:
        h = f"No fire detected on a monitored Lagos dumpsite since {dstr(last['_day'])}"
else:
    h = "No fire detected on a monitored Lagos dumpsite"
lede = []
if last:
    lede.append(f"The latest detection was at {last['site']}, {ago} days ago, during a {last['_pass'].lower()} pass.")
if last_night:
    lede.append(f"The last night-time detection, the stronger sign of burning waste, was at {last_night['site']} on {dstr(last_night['_day'])}.")
lede.append("Satellites cannot see fires under cloud or burning underground, so a quiet spell is not proof of no fire.")

brief = []
for s in active:
    st = "Active" if s["status"] == "Active" else s["status"]
    stcls = "st-on" if s["status"] in ("Active",) else "st-unv"
    st_line = (f'{st}, as of {s["status_as_of"]}' if s["status_as_of"] else st)
    days = (today - dt.date.fromisoformat(next(d["date"] for d in det if d["sid"] == s["id"]))).days if s["last"] else None
    lastline = f'Last fire: <span class="num">{e(s["last"])}</span> · <span class="num">{days}</span> days ago' if s["last"] else "No fire on record"
    hot = s["fire_days_30d"] > 0
    brief.append(
        f'<li><button type="button" class="site{" hot" if hot else ""}" data-site="{s["id"]}">'
        f'<span class="sh"><span class="nm">{e(s["name"])}</span><span class="st {stcls}"><i></i>{e(st_line)}</span></span>'
        f'<span class="ln">{lastline}</span>'
        f'<span class="ln">{e(night_note(s))}</span>'
        f'<span class="ln meta2"><span class="num">{s["fire_days"]}</span> fire days since {hist_from.year}'
        f'{"" if confirmed(s) else " · Approx. boundary"}</span></button></li>')
overview = "\n".join(brief)
planned_note = ", ".join(f'{s["name"]} ({s["area"]})' if s["area"] and s["area"] != s["name"] else s["name"] for s in sites if s["monitoring"] != "active")

rows = []
for i, f in enumerate(fires):
    w = f["_wat"]
    cls = ("" if i < 8 else "older ") + ("y1 " if (today - f["_day"]).days < 365 else "")
    pas = '<b class="night">NIGHT</b>' if f["_pass"] == "Night" else '<span class="day">Day</span>'
    rows.append(f'<tr class="{cls.strip()}" data-id="{e(f["id"])}" tabindex="0"><td class="num">{w.day:02d} {MON[w.month - 1]} {w.year}<small>{w:%H:%M}</small></td>'
                f'<td>{e(f["site"])}</td><td>{pas}</td><td class="num r">{f["frp"]:.1f}</td></tr>')
logrows = "\n".join(rows) or '<tr><td colspan="4">No detections on record.</td></tr>'
n12 = len([f for f in fires if (today - f["_day"]).days < 365])

headline = h
summary_txt = h + ". " + " ".join(lede[:2]) + " Fire days on record since " + dstr(hist_from) + ": " + \
              ", ".join(f"{s['name']} {s['fire_days']}" for s in active) + "."
ld = json.dumps({"@context": "https://schema.org", "@type": "Dataset", "name": "Lagos Dumpsite Fire Tracker",
                 "description": "Satellite (NASA FIRMS VIIRS) heat detections inside monitored Lagos dumpsite boundaries. " + summary_txt,
                 "url": URL, "dateModified": now.isoformat(timespec="minutes"), "spatialCoverage": "Lagos, Nigeria",
                 "temporalCoverage": f"{hist_from.isoformat()}/{today.isoformat()}",
                 "isBasedOn": "https://firms.modaps.eosdis.nasa.gov/",
                 "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": URL + "fires.csv"},
                                  {"@type": "DataDownload", "encodingFormat": "application/geo+json", "contentUrl": URL + "sites.geojson"}]})

reg = []
for s in sites:
    c = f"{s['centre'][0]:.4f}, {s['centre'][1]:.4f}" if s["centre"] else "—"
    st = s["status"] + (f" (as of {s['status_as_of']})" if s["status_as_of"] else "")
    reg.append(f'<tr><th scope="row">{e(s["name"])}</th><td>{e(s["area"])}</td><td>{e(st)}</td><td class="num">{c}</td>'
               f'<td>{e(s["boundary_source"])}</td></tr>')
register = "\n".join(reg)

tpl = open(os.path.join(HERE, "templates", "index.template.html")).read()
for k, v in {"ASOF": e(asof), "LASTDET": e(lastdet), "HEADLINE": e(h), "LEDE": " ".join(e(x) for x in lede),
             "OVERVIEW": overview, "PLANNED": e(planned_note), "LOGROWS": logrows, "N_ALL": str(len(fires)),
             "N_12": str(n12), "REGISTER": register, "FROM": dstr(hist_from), "FAILED": str(failed),
             "SUMMARY": e(summary_txt), "JSONLD": ld.replace("</", "<\\/")}.items():
    tpl = tpl.replace("{{" + k + "}}", v)
open(D("index.html"), "w").write(tpl)
print("rendered", len(fires), "records")
