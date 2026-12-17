# Lagos Dumpsite Fire Tracker
Map-first monitor of NASA VIIRS satellite heat detections on Lagos dumpsites.
Live site: https://edwagge.github.io/lagos-dumpsite-fire-tracker/

How it works
- `fetch_fires.py` (every 3 h, GitHub Actions) pulls VIIRS SNPP, NOAA-20 and NOAA-21 near-real-time data from NASA FIRMS, keeps detections inside each site's buffered polygon, sends Telegram alerts.
- `backfill.py` ("Load fire history" workflow) rebuilds the archive from 2015.
- `build_sites.py` ("Update site boundaries" workflow) builds `docs/sites.geojson` from `sites_config.json` and OpenStreetMap.
- `render_static.py` pre-renders `docs/index.html` (readable without JavaScript) and writes `detections.json`, `summary.json`, `fires.csv` and per-site CSVs.
- Front end: `docs/app.js` + `docs/style.css`, Leaflet (self-hosted), self-hosted fonts.

Site status lives in `sites_config.json` (`status.state` = active / closed / rehabilitating, with `as_of` and `source`). It is shown only when a source is given.

Secrets: FIRMS_KEY, TELEGRAM_TOKEN, TELEGRAM_CHAT. Approach credit: Bakoteh Fire Watch (The Gambia). Code here is original.
