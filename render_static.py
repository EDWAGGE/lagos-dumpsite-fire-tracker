"""Turn the saved data into static HTML (so the page never shows a blank 'loading' state)
and a CSV download. Reads templates/index.template.html, writes docs/index.html and docs/fires.csv."""
import csv, datetime as dt, html, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
D = lambda *p: os.path.join(HERE, "docs", *p)
UTC, WAT = dt.timezone.utc, dt.timezone(dt.timedelta(hours=1))
MON = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
e = html.escape

def load(p, default):
    return json.load(open(p)) if os.path.exists(p) else default

fires = load(D("fires.json"), []); status = load(D("status.json"), {})
cfg = load(os.path.join(HERE, "sites_config.json"), [])
geo = load(D("sites.geojson"), {"features": []})
src = {f["properties"]["id"]: f["properties"]["boundary_source"] for f in geo["features"] if f["properties"]["kind"] != "planned"}
centre = {}
for f in geo["features"]:
    if f["properties"]["kind"] == "boundary" and f["geometry"]:
        ring = f["geometry"]["coordinates"][0] if f["geometry"]["type"] == "Polygon" else f["geometry"]["coordinates"][0][0]
        centre[f["properties"]["id"]] = (sum(p[1] for p in ring) / len(ring), sum(p[0] for p in ring) / len(ring))
def cstr(i):
    if i not in centre: return "—"
    la, lo = centre[i]
    return f'<a href="https://www.openstreetmap.org/?mlat={la:.4f}&amp;mlon={lo:.4f}#map=16/{la:.4f}/{lo:.4f}">{la:.4f}, {lo:.4f}</a>'

for f in fires:
    t = dt.datetime.strptime(f["date"] + f["time"].zfill(4), "%Y-%m-%d%H%M").replace(tzinfo=UTC)
    f["_utc"], f["_wat"] = t, t.astimezone(WAT)
    f["_day"] = f["_wat"].date()
    f["sat"] = f.get("sat", "VIIRS")
fires.sort(key=lambda f: f["_utc"], reverse=True)

def dstr(d): return f"{d.day} {MON[d.month-1]} {d.year}"
upd = dt.datetime.fromisoformat(status["updated"]).astimezone(WAT) if status.get("updated") else None
now = upd or dt.datetime.now(WAT)
today = now.date()
days30 = [today - dt.timedelta(days=29 - i) for i in range(30)]
asof = f"{now.day} {MON[now.month-1].upper()} {now.year}, {now:%H:%M} WAT" if upd else "PENDING FIRST RUN"
hist_from = dt.date.fromisoformat(status["history_from"]) if status.get("history_from") else today

active = [c for c in cfg if c["monitoring"] == "active"]
planned = [c for c in cfg if c["monitoring"] != "active"]
by = {}
for c in active:
    mine = [f for f in fires if f["site"] == c["name"]]
    days = {f["_day"] for f in mine}
    by[c["name"]] = {"days": days, "d30": [d for d in days30 if d in days],
                     "ytd": len([d for d in days if d.year == today.year]), "rec": len(days)}
all30 = {(s, d) for s, v in by.items() for d in v["d30"]}
hit = [s for s, v in by.items() if v["d30"]]
failed = status.get("failed_windows", 0)

if hit:
    headline = f"Satellite heat detected on {len(hit)} of {len(active)} monitored Lagos dumpsites in the last 30 days"
else:
    headline = f"No satellite heat detected on the {len(active)} monitored Lagos dumpsites in the last 30 days"
deck = ("Sites with detections: " + "; ".join(f"{s} ({len(by[s]['d30'])} {'day' if len(by[s]['d30'])==1 else 'days'})" for s in hit) + "."
        if hit else "A clear result is not proof of no fire. Underground burning and cloud cover are invisible to the satellites.")

keyfigs = f"""<dl class="figs">
<div><dt>Fire days, last 30 days</dt><dd class="num big">{len(all30)}</dd></div>
<div><dt>Fire days, {today.year} to date</dt><dd class="num big">{sum(v['ytd'] for v in by.values())}</dd></div>
<div><dt>Fire days on record, from {dstr(hist_from)}</dt><dd class="num big">{sum(v['rec'] for v in by.values())}</dd></div>
<div><dt>Sites</dt><dd class="num">{len(active)} monitored, {len(planned)} planned</dd></div>
</dl>
<p class="fine">A fire day is one calendar day (WAT) on which a satellite detected heat inside a site's buffered boundary. Both satellites are merged.</p>"""

rows = []
for c in cfg:
    if c["monitoring"] == "active":
        v = by[c["name"]]
        rows.append(f'<tr><th scope="row">{e(c["name"])}</th><td>{e(c.get("area",""))}</td><td>Active</td><td class="num">{cstr(c["id"])}</td><td>{e(src.get(c["id"],"—"))}</td><td>Not verified</td><td class="num r">{len(v["d30"])}</td><td class="num r">{v["rec"]}</td></tr>')
    else:
        rows.append(f'<tr><th scope="row">{e(c["name"])}</th><td>{e(c.get("area",""))}</td><td>Planned</td><td class="num">—</td><td>No boundary yet</td><td>Not verified</td><td class="num r">—</td><td class="num r">—</td></tr>')
sites_table = "\n".join(rows)

def strip(name):
    cells = []
    for i, d in enumerate(days30):
        n = len([f for f in fires if f["site"] == name and f["_day"] == d])
        cells.append(f'<rect x="{i*10}" y="0" width="8" height="22" class="{"hot" if n else "cold"}"><title>{dstr(d)}: {n} detection{"" if n==1 else "s"}</title></rect>')
    on = ", ".join(dstr(d) for d in by[name]["d30"]) or "none"
    return f'<svg class="strip" viewBox="0 0 298 22" role="img" aria-label="{e(name)}, last 30 days. Fire days: {on}.">{"".join(cells)}</svg>'
act = []
for c in active:
    v = by[c["name"]]
    act.append(f'<div class="logrow"><div class="logname">{e(c["name"])}<span>{e(c.get("area",""))}</span></div>{strip(c["name"])}<div class="logn num">{len(v["d30"])}<span> fire days</span></div></div>')
for c in planned:
    act.append(f'<div class="logrow muted"><div class="logname">{e(c["name"])}<span>{e(c.get("area",""))}</span></div><div class="logplan">Not monitored yet</div><div class="logn num">—</div></div>')
activity = "\n".join(act) + f'<div class="logaxis num"><span>{dstr(days30[0])}</span><span>{dstr(days30[-1])}</span></div>'

CONF = {"h": "High", "n": "Nominal", "l": "Low"}
det = []
for f in fires[:40]:
    w = f["_wat"]
    det.append(f'<tr><td class="num" data-sort="{f["_utc"].isoformat()}">{w.day} {MON[w.month-1]} {w.year}, {w:%H:%M}</td><td>{e(f["site"])}</td><td>{e(f["sat"])}</td><td>{CONF.get(str(f.get("confidence","")).lower()[:1], e(str(f.get("confidence",""))))}</td><td class="num r" data-sort="{f["frp"]}">{f["frp"]:.1f}</td></tr>')
detections = "\n".join(det) if det else '<tr><td colspan="5" class="empty">No detections on record.</td></tr>'
more = f"Showing the latest {min(40,len(fires))} of {len(fires)} records." if fires else ""

yrs = range(today.year, hist_from.year - 1, -1)
mx = max([1] + [len({f["_day"] for f in fires if f["site"] == c["name"] and f["_day"].year == y}) for c in active for y in yrs])
head = "".join(f'<th scope="col" class="r">{e(c["name"])}</th>' for c in active)
yr = []
for y in yrs:
    cells = ""
    for c in active:
        n = len({f["_day"] for f in fires if f["site"] == c["name"] and f["_day"].year == y})
        cells += f'<td class="num r"><span class="bar" style="width:{n/mx*70:.0f}px"></span>{n}</td>'
    yr.append(f'<tr><th scope="row" class="num">{y}</th>{cells}</tr>')
years = f'<table class="data"><thead><tr><th scope="col">Year</th>{head}</tr></thead><tbody>{"".join(yr)}</tbody></table>'
gap = f"{failed} five-day download windows failed during the archive load, so some days are missing." if failed else ""

URL = "https://edwagge.github.io/lagos-dumpsite-fire-tracker/"
ld = json.dumps({"@context": "https://schema.org", "@type": "Dataset", "name": "Lagos Dumpsite Fire Tracker",
    "description": f"{headline}. Satellite (NASA FIRMS VIIRS) heat detections inside monitored Lagos dumpsite boundaries, {dstr(hist_from)} to {dstr(today)}.",
    "url": URL, "dateModified": now.isoformat(timespec="minutes"), "spatialCoverage": "Lagos, Nigeria",
    "temporalCoverage": f"{hist_from.isoformat()}/{today.isoformat()}", "isBasedOn": "https://firms.modaps.eosdis.nasa.gov/",
    "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": URL + "fires.csv"},
                     {"@type": "DataDownload", "encodingFormat": "application/geo+json", "contentUrl": URL + "sites.geojson"}]})
summary = e(f"{headline}. Fire days on record since {dstr(hist_from)}: " + ", ".join(f"{k} {v['rec']}" for k, v in by.items()) + ".")
tpl = open(os.path.join(HERE, "templates", "index.template.html")).read()
for k, v in {"ASOF": asof, "HEADLINE": e(headline), "DECK": e(deck), "KEYFIGS": keyfigs, "SITES_TABLE": sites_table,
             "ACTIVITY": activity, "DETECTIONS": detections, "MORE": more, "YEARS": years, "GAP": e(gap),
             "FROM": dstr(hist_from), "JSONLD": ld.replace("</", "<\\/"), "SUMMARY": summary}.items():
    tpl = tpl.replace("{{" + k + "}}", v)
open(D("index.html"), "w").write(tpl)

with open(D("fires.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["datetime_wat", "datetime_utc", "site", "satellite", "confidence", "frp_mw", "lat", "lon"])
    for f in fires:
        w.writerow([f["_wat"].strftime("%Y-%m-%d %H:%M"), f["_utc"].strftime("%Y-%m-%d %H:%M"), f["site"], f["sat"],
                    CONF.get(str(f.get("confidence", "")).lower()[:1], f.get("confidence", "")), f["frp"], f"{f['lat']:.5f}", f"{f['lon']:.5f}"])
print("rendered", len(fires), "records")
