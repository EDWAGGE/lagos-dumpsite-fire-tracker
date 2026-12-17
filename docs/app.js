/* Lagos Dumpsite Fire Tracker: tabs, progressive disclosure, map focus and two-way sync. Vanilla JS. */
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var RED = "#BB1919", GREY = "#6B7280", INK = "#141414";
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var fmtWat = function (w) { var d = w.slice(0, 10).split("-"); return +d[2] + " " + MON[+d[1] - 1] + " " + d[0] + ", " + w.slice(11) + " WAT"; };

  var state = { range: "recent", poly: true, buffer: false, pass: ["Night", "Day"], sat: ["SNPP", "NOAA-20", "NOAA-21"],
                zone: ["Inside polygon", "Buffer zone", "Approx. boundary"], sel: null };
  var det = {}, list = [], map, markers = {}, siteBounds = {}, polyLayer, bufLayer, today = new Date();

  /* ---------- tabs ---------- */
  var tabs = $$(".tabs [role=tab]");
  function showTab(id) {
    tabs.forEach(function (t) {
      var on = t.id === id;
      t.setAttribute("aria-selected", on ? "true" : "false"); t.tabIndex = on ? 0 : -1;
      $("#" + t.getAttribute("aria-controls")).hidden = !on;
    });
  }
  tabs.forEach(function (t, i) {
    t.addEventListener("click", function () { showTab(t.id); });
    t.addEventListener("keydown", function (ev) {
      var k = ev.key === "ArrowRight" ? 1 : ev.key === "ArrowLeft" ? -1 : 0;
      if (k) { var n = tabs[(i + k + tabs.length) % tabs.length]; n.focus(); showTab(n.id); }
    });
  });
  showTab("t-over");

  /* ---------- log: range + filters (progressive disclosure) ---------- */
  var rows = $$("#log tbody tr[data-id]");
  function matches(d) {
    return d && state.pass.indexOf(d.pass) > -1 && state.sat.indexOf(d.sat) > -1 && state.zone.indexOf(d.zone) > -1;
  }
  function renderLog() {
    var shown = 0, alt = false;
    rows.forEach(function (tr) {
      var d = det[tr.dataset.id], ok = d ? matches(d) : true;
      if (ok && state.range === "1y" && d) ok = (today - new Date(d.date + "T00:00:00Z")) / 864e5 < 365;
      if (ok && state.range === "recent") ok = shown < 8;
      tr.classList.toggle("hide", !ok);
      if (ok) { shown++; tr.classList.toggle("alt", alt); alt = !alt; }
    });
    $("#logempty").hidden = shown > 0;
  }
  $$(".seg button").forEach(function (b) {
    b.addEventListener("click", function () {
      state.range = b.dataset.range;
      $$(".seg button").forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
      renderLog();
    });
  });
  renderLog();

  /* ---------- layer strip ---------- */
  var more = $(".more");
  more.addEventListener("click", function () {
    var open = more.getAttribute("aria-expanded") !== "true";
    more.setAttribute("aria-expanded", open ? "true" : "false");
    $("#morefilters").hidden = !open;
  });
  $("#layers").addEventListener("change", function () {
    var f = $("#layers");
    state.poly = f.poly.checked; state.buffer = f.buffer.checked;
    ["pass", "sat", "zone"].forEach(function (k) {
      state[k] = $$("input[name=" + k + "]", f).filter(function (i) { return i.checked; }).map(function (i) { return i.value; });
    });
    applyMap(); renderLog();
  });

  /* ---------- selection sync ---------- */
  function markerStyle(d, selected) {
    var hot = d.pass === "Night" || (today - new Date(d.date + "T00:00:00Z")) / 864e5 < 365;
    var c = hot ? RED : GREY;
    return { radius: 4 + Math.min(9, Math.sqrt(Math.max(d.frp, .3)) * 2.2), color: selected ? INK : c,
             weight: selected ? 3 : 1, fillColor: c, fillOpacity: .45 };
  }
  function select(id, from) {
    if (state.sel && markers[state.sel]) markers[state.sel].setStyle(markerStyle(det[state.sel], false));
    state.sel = id;
    rows.forEach(function (tr) { tr.classList.toggle("sel", tr.dataset.id === id); });
    var m = markers[id];
    if (m) { m.setStyle(markerStyle(det[id], true)); m.bringToFront(); }
    if (from === "row" && m) {
      setFocusButton(null);
      map.flyTo(m.getLatLng(), Math.max(map.getZoom(), 16), { duration: .6 });
      setTimeout(function () { m.openPopup(); }, 650);
      if (window.matchMedia("(max-width: 899px)").matches) $("#map").scrollIntoView({ behavior: "smooth", block: "start" });
    }
    if (from === "map") {
      showTab("t-log");
      var tr = $('#log tr[data-id="' + id + '"]');
      if (tr && tr.classList.contains("hide")) {
        state.range = "all";
        $$(".seg button").forEach(function (o) { o.setAttribute("aria-pressed", o.dataset.range === "all" ? "true" : "false"); });
        renderLog();
      }
      if (tr) tr.scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
  }
  rows.forEach(function (tr) {
    tr.addEventListener("click", function () { if (map) select(tr.dataset.id, "row"); });
    tr.addEventListener("keydown", function (ev) { if ((ev.key === "Enter" || ev.key === " ") && map) { ev.preventDefault(); select(tr.dataset.id, "row"); } });
  });

  /* ---------- site focus ---------- */
  function setFocusButton(id) {
    $$(".focus button").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.focus === id ? "true" : "false"); });
    $$(".site").forEach(function (b) { b.classList.toggle("sel", b.dataset.site === id); });
  }
  function focusSite(id) {
    if (!map) return;
    setFocusButton(id);
    if (id === "all" || !siteBounds[id]) {
      var all = L.latLngBounds([]); Object.keys(siteBounds).forEach(function (k) { all.extend(siteBounds[k]); });
      map.flyToBounds(all.pad(.1), { duration: .8 });
    } else {
      map.flyToBounds(siteBounds[id].pad(.25), { duration: .8, maxZoom: 16 });
    }
  }
  $$(".focus button").forEach(function (b) { b.addEventListener("click", function () { focusSite(b.dataset.focus); }); });
  $$(".site").forEach(function (b) {
    b.addEventListener("click", function () {
      focusSite(b.dataset.site);
      if (window.matchMedia("(max-width: 899px)").matches) $("#map").scrollIntoView({ behavior: "smooth", block: "start" });
    });
  });

  /* ---------- popup ---------- */
  function popup(d) {
    var ll = d.lat.toFixed(5) + ", " + d.lon.toFixed(5);
    return '<div class="pop"><h3>' + esc(d.site) + "</h3><table>" +
      "<tr><th>Time</th><td>" + fmtWat(d.wat) + "</td></tr>" +
      "<tr><th>Pass</th><td" + (d.pass === "Night" ? ' class="night">NIGHT' : ">Day") + "</td></tr>" +
      "<tr><th>Zone</th><td>" + esc(d.zone) + "</td></tr>" +
      "<tr><th>Satellite</th><td>" + esc(d.sat) + "</td></tr>" +
      "<tr><th>Confidence</th><td>" + esc(d.conf) + "</td></tr>" +
      "<tr><th>Intensity</th><td>" + d.frp.toFixed(2) + " MW</td></tr>" +
      "<tr><th>Lat, lon</th><td>" + ll + "</td></tr></table>" +
      '<div class="acts"><button type="button" class="btn copy" data-ll="' + ll + '">Copy coordinates</button>' +
      '<a class="btn" target="_blank" rel="noopener" href="https://www.openstreetmap.org/?mlat=' + d.lat + "&mlon=" + d.lon +
      "#map=17/" + d.lat + "/" + d.lon + '">Open in OpenStreetMap</a></div></div>';
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest && ev.target.closest(".copy"); if (!b) return;
    var t = b.dataset.ll, done = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy coordinates"; }, 1500); };
    if (navigator.clipboard) navigator.clipboard.writeText(t).then(done, function () { window.prompt("Coordinates", t); });
    else window.prompt("Coordinates", t);
  });

  /* ---------- map ---------- */
  function applyMap() {
    if (!map) return;
    list.forEach(function (d) {
      var m = markers[d.id], on = matches(d);
      if (on && !map.hasLayer(m)) m.addTo(map);
      if (!on && map.hasLayer(m)) map.removeLayer(m);
    });
    state.poly ? polyLayer.addTo(map) : map.removeLayer(polyLayer);
    state.buffer ? bufLayer.addTo(map) : map.removeLayer(bufLayer);
  }

  Promise.all(["detections.json", "summary.json", "sites.geojson"].map(function (u) {
    return fetch(u).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); });
  })).then(function (res) {
    list = res[0]; var sum = res[1], geo = res[2];
    list.forEach(function (d) { det[d.id] = d; });
    if (sum.today) today = new Date(sum.today + "T00:00:00Z");
    renderLog();
    if (!window.L) return;
    $("#map").innerHTML = "";
    map = L.map("map", { zoomControl: false, keyboard: true, scrollWheelZoom: true });
    L.control.zoom({ position: "topright" }).addTo(map);
    L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
      maxZoom: 19, subdomains: "abcd",
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> © <a href="https://carto.com/attributions">CARTO</a> · NASA FIRMS'
    }).addTo(map);

    polyLayer = L.featureGroup(); bufLayer = L.featureGroup();
    var anchors = L.featureGroup().addTo(map);
    geo.features.forEach(function (f) {
      if (!f.geometry) return;
      var p = f.properties, approx = p.boundary_source.indexOf('("') < 0;
      if (p.kind === "buffer") {
        L.geoJSON(f, { interactive: false, style: { color: GREY, weight: 1, dashArray: "2 4", fill: false } }).addTo(bufLayer);
        siteBounds[p.id] = L.geoJSON(f).getBounds();
      } else {
        L.geoJSON(f, { style: { color: INK, weight: 1.5, dashArray: approx ? "6 5" : null, fillColor: INK, fillOpacity: .04 } })
          .on("click", function () { focusSite(p.id); }).addTo(polyLayer);
        var c = L.geoJSON(f).getBounds().getCenter();
        L.marker(c, { keyboard: true, title: p.name, alt: p.name,
                      icon: L.divIcon({ className: "anchor", iconSize: [10, 10] }) })
          .bindTooltip(esc(p.name) + (approx ? "<small>Approx. boundary</small>" : ""), { permanent: true, direction: p.id === "solous" ? "left" : "right", offset: [p.id === "solous" ? -8 : 8, 0], className: "lbl-site" })
          .on("click", function () { focusSite(p.id); }).addTo(anchors);
      }
    });
    list.slice().reverse().forEach(function (d) {
      markers[d.id] = L.circleMarker([d.lat, d.lon], markerStyle(d, false))
        .bindPopup(popup(d), { maxWidth: 300 })
        .on("click", function () { select(d.id, "map"); });
    });
    var all = L.latLngBounds([]); Object.keys(siteBounds).forEach(function (k) { all.extend(siteBounds[k]); });
    if (window.matchMedia("(max-width: 899px)").matches && siteBounds.olusosun && siteBounds.solous) {
      // small screens: open on metro Lagos; the "Epe →" button jumps east
      map.fitBounds(L.latLngBounds([]).extend(siteBounds.olusosun).extend(siteBounds.solous).pad(.7));
      setFocusButton(null);
    } else {
      map.fitBounds(all.isValid() ? all.pad(.1) : L.latLngBounds([[6.4, 3.1], [6.7, 4.1]]));
    }
    applyMap();
    window.addEventListener("resize", function () { map.invalidateSize(); });
  }).catch(function () {
    $("#map").innerHTML = '<p class="nomap">The map could not load. The briefing and log hold the same information.</p>';
  });
})();
