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

failed = status.get("failed_windows", 0)
from geo import inside
CONF = {"h": "High", "n": "Nominal", "l": "Low"}
approx = {c["name"] for c in cfg if src.get(c["id"], "").startswith("approximate")}
core = {}
for f in geo["features"]:
    p = f["properties"]
    if p["kind"] == "boundary" and f["geometry"]:
        g = f["geometry"]; polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        core[p["name"]] = [poly[0] for poly in polys]
for f in fires:
    f["_pass"] = "Night" if not 6 <= f["_wat"].hour < 18 else "Day"
    if f["site"] in approx: f["_zone"] = "Approx. boundary"
    elif any(inside(f["lon"], f["lat"], r) for r in core.get(f["site"], [])): f["_zone"] = "Inside boundary"
    else: f["_zone"] = "Buffer zone"

active = [c for c in cfg if c["monitoring"] == "active"]
planned = [c for c in cfg if c["monitoring"] != "active"]
def mstart(d, back):  # first day of the month `back` months before d's month
    y, m = d.year, d.month - back
    while m < 1: m += 12; y -= 1
    return dt.date(y, m, 1)
months12 = [mstart(today, 11 - i) for i in range(12)]
yrs_list = list(range(hist_from.year, today.year + 1))
by = {}
for c in active:
    mine = [f for f in fires if f["site"] == c["name"]]
    days = {f["_day"] for f in mine}
    by[c["name"]] = {"mine": mine, "days": days, "d30": [d for d in days30 if d in days],
                     "d365": len([d for d in days if d >= months12[0]]),
                     "rec": len(days), "night": len([f for f in mine if f["_pass"] == "Night"]),
                     "last": max(days) if days else None}

last = fires[0] if fires else None
STATUS_LABEL = {"active": "Active", "closed": "Closed", "rehabilitating": "Under rehabilitation"}
def status_html(c):
    s = c.get("status") or {}
    if s.get("state") in STATUS_LABEL and s.get("source"):
        since = f', since {e(s["since"])}' if s.get("since") else ""
        return f'<a href="{e(s["source"])}">{STATUS_LABEL[s["state"]]}{since}</a>'
    return "Not verified"

if last:
    ago = (today - last["_day"]).days
    headline = f"Last satellite-detected fire on a monitored Lagos dumpsite: {dstr(last['_day'])}, at {last['site']}"
    deck = (f"{ago} days ago. " if ago > 1 else "Today. " if ago == 0 else "Yesterday. ") + \
           ("No detections in the last 30 days. " if ago > 30 else "") + \
           (f"{last['site']}'s boundary is approximate, so this may be a nearby bush or farm burn. " if last["site"] in approx else "") + \
           (lambda n: f"Last night-time detection: {dstr(n['_day'])}, {n['site']}. " if n else "")(next((f for f in fires if f["_pass"] == "Night"), None)) + \
           "Satellites miss underground burning and fires under cloud, so quiet periods are not proof of no fire."
else:
    ago = None
    headline = "No satellite-detected fire on a monitored Lagos dumpsite on record"
    deck = "Satellites miss underground burning and fires under cloud."
tot_night = sum(v["night"] for v in by.values()); tot_det = sum(len(v["mine"]) for v in by.values())
keyfigs = f"""<dl class="figs">
<div><dt>Days since last detection</dt><dd class="num big">{ago if ago is not None else "—"}</dd></div>
<div><dt>Fire days, last 12 months</dt><dd class="num big">{sum(v['d365'] for v in by.values())}</dd></div>
<div><dt>Fire days on record, from {dstr(hist_from)}</dt><dd class="num big">{sum(v['rec'] for v in by.values())}</dd></div>
<div><dt>Night-time detections</dt><dd class="num">{tot_night} of {tot_det}</dd></div>
</dl>
<p class="fine">A fire day is one calendar day (WAT) with at least one detection. Night passes (about 02:00 WAT) are stronger evidence of waste burning than afternoon passes (about 14:00 WAT), when bush and farm burning is common.</p>"""

rows = []
for c in cfg:
    if c["monitoring"] == "active":
        v = by[c["name"]]
        ns = f'{v["night"]} of {len(v["mine"])}' if v["mine"] else "—"
        rows.append(f'<tr><th scope="row">{e(c["name"])}</th><td>{e(c.get("area",""))}</td><td>{status_html(c)}</td><td class="num">{cstr(c["id"])}</td><td class="wrap">{e(src.get(c["id"],"—"))}</td><td class="num r">{v["d365"]}</td><td class="num r">{v["rec"]}</td><td class="num r">{ns}</td><td class="num">{dstr(v["last"]) if v["last"] else "—"}</td></tr>')
    else:
        rows.append(f'<tr><th scope="row">{e(c["name"])}</th><td>{e(c.get("area",""))}</td><td>{status_html(c)}</td><td class="num">—</td><td>Not monitored; no boundary yet</td><td class="num r">—</td><td class="num r">—</td><td class="num r">—</td><td class="num">—</td></tr>')
sites_table = "\n".join(rows)

def strip(name, buckets, unit):
    """buckets: list of (label, set-of-days-test) -> one cell each, shaded by fire days"""
    counts = [(lab, len({d for d in by[name]["days"] if test(d)})) for lab, test in buckets]
    mx = max([1] + [n for _, n in counts]); n = len(counts); w = 300 / n
    cells = "".join(f'<rect x="{i*w:.2f}" y="0" width="{w-2:.2f}" height="22" class="{"hot" if k else "cold"}"' +
                    (f' fill-opacity="{0.35 + 0.65*k/mx:.2f}"' if k else "") +
                    f'><title>{lab}: {k} fire day{"" if k==1 else "s"}</title></rect>' for i, (lab, k) in enumerate(counts))
    on = ", ".join(f"{lab} ({k})" for lab, k in counts if k) or "none"
    total = sum(k for _, k in counts)
    return f'<svg class="strip" viewBox="0 0 300 22" preserveAspectRatio="none" role="img" aria-label="{e(name)}, fire days per {unit}: {e(on)}.">{cells}</svg>', total

views = {
    "30d": ([(dstr(d), (lambda x, d=d: x == d)) for d in days30], "day", dstr(days30[0]), dstr(days30[-1])),
    "12m": ([(f"{MON[m.month-1]} {m.year}", (lambda x, m=m: x.year == m.year and x.month == m.month)) for m in months12], "month",
            f"{MON[months12[0].month-1]} {months12[0].year}", f"{MON[months12[-1].month-1]} {months12[-1].year}"),
    "all": ([(str(y), (lambda x, y=y: x.year == y)) for y in yrs_list], "year", str(yrs_list[0]), str(yrs_list[-1])),
}
panels = []
for key, (buckets, unit, a, b) in views.items():
    rws = []
    for c in active:
        svg, total = strip(c["name"], buckets, unit)
        rws.append(f'<div class="logrow"><div class="logname">{e(c["name"])}<span>{e(c.get("area",""))}</span></div>{svg}<div class="logn num">{total}<span> fire days</span></div></div>')
    for c in planned:
        rws.append(f'<div class="logrow muted"><div class="logname">{e(c["name"])}<span>{e(c.get("area",""))}</span></div><div class="logplan">Not monitored yet</div><div class="logn num">—</div></div>')
    note = {"30d": "One cell per day.", "12m": "One cell per month. Darker means more fire days.", "all": "One cell per year. Darker means more fire days."}[key]
    panels.append(f'<div class="logpanel" data-view="{key}"{"" if key == "12m" else " hidden"}><p class="fine nomargin">{note}</p><div class="log">{"".join(rws)}<div class="logaxis num"><span>{a}</span><span>{b}</span></div></div></div>')
activity = "\n".join(panels)

det = []
for f in fires[:60]:
    w = f["_wat"]
    det.append(f'<tr><td class="num" data-sort="{f["_utc"].isoformat()}">{w.day} {MON[w.month-1]} {w.year}, {w:%H:%M}</td><td>{e(f["site"])}</td><td>{f["_pass"]}</td><td>{f["_zone"]}</td><td>{e(f["sat"])}</td><td>{CONF.get(str(f.get("confidence","")).lower()[:1], e(str(f.get("confidence",""))))}</td><td class="num r" data-sort="{f["frp"]}">{f["frp"]:.1f}</td></tr>')
detections = "\n".join(det) if det else '<tr><td colspan="7" class="empty">No detections on record.</td></tr>'
more = f"Showing the latest {min(60,len(fires))} of {len(fires)} records." if fires else ""

yrs = range(today.year, hist_from.year - 1, -1)
mx = max([1] + [len({d for d in by[c["name"]]["days"] if d.year == y}) for c in active for y in yrs])
head = "".join(f'<th scope="col" class="r">{e(c["name"])}</th>' for c in active)
yr = []
for y in yrs:
    cells = ""
    for c in active:
        n = len({d for d in by[c["name"]]["days"] if d.year == y})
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
    w = csv.writer(fh); w.writerow(["datetime_wat", "datetime_utc", "site", "pass", "zone", "satellite", "confidence", "frp_mw", "lat", "lon"])
    for f in fires:
        w.writerow([f["_wat"].strftime("%Y-%m-%d %H:%M"), f["_utc"].strftime("%Y-%m-%d %H:%M"), f["site"], f["_pass"], f["_zone"], f["sat"],
                    CONF.get(str(f.get("confidence", "")).lower()[:1], f.get("confidence", "")), f["frp"], f"{f['lat']:.5f}", f"{f['lon']:.5f}"])
print("rendered", len(fires), "records")
