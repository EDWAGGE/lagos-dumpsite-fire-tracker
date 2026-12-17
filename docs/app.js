/* Lagos Dumpsite Fire Tracker: map, filters, incident log and site drawer. Vanilla JS, no build step. */
(function () {
  "use strict";
  document.documentElement.classList.add("js");
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var FIRE = "#C43B21", OLIVE = "#3F5A43", INK = "#161614", SLATE = "#5A5A55";
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var fmtWat = function (w) { var d = w.slice(0, 10).split("-"); return d[2] + " " + MON[+d[1] - 1] + " " + d[0] + " " + w.slice(11); };

  var state = { range: "all", poly: true, buffer: false, pass: ["Night", "Day"], sat: ["SNPP", "NOAA-20", "NOAA-21"],
                zone: ["Inside polygon", "Buffer zone", "Approx. boundary"] };
  var data = { det: [], sum: null, geo: null }, map, markers = {}, polyLayers = {}, bufLayer, polyLayer, today;
  var pane = $("#pane"), handle = $(".handle"), isMobile = function () { return window.matchMedia("(max-width: 859px)").matches; };

  /* ---------- tabs ---------- */
  var tabs = $$(".tabs [role=tab]");
  function showTab(id) {
    $("#drawer").hidden = true;
    tabs.forEach(function (t) {
      var on = t.id === id;
      t.setAttribute("aria-selected", on ? "true" : "false");
      t.tabIndex = on ? 0 : -1;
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
  showTab("t-log");

  /* ---------- mobile bottom sheet ---------- */
  function sheet(open) {
    pane.classList.toggle("open", open);
    handle.setAttribute("aria-expanded", open ? "true" : "false");
  }
  handle.addEventListener("click", function () { sheet(!pane.classList.contains("open")); });

  /* ---------- filters ---------- */
  function inRange(d) {
    if (state.range === "all") return true;
    return (today - new Date(d.date + "T00:00:00Z")) / 864e5 < +state.range;
  }
  function visible(d) {
    return inRange(d) && state.pass.indexOf(d.pass) > -1 && state.sat.indexOf(d.sat) > -1 && state.zone.indexOf(d.zone) > -1;
  }
  $$(".range button").forEach(function (b) {
    b.addEventListener("click", function () {
      state.range = b.dataset.range;
      $$(".range button").forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
      apply();
    });
  });
  $("#layers").addEventListener("change", function () {
    var f = $("#layers");
    state.poly = f.poly.checked; state.buffer = f.buffer.checked;
    ["pass", "sat", "zone"].forEach(function (k) {
      state[k] = $$("input[name=" + k + "]", f).filter(function (i) { return i.checked; }).map(function (i) { return i.value; });
    });
    apply();
  });
  if (isMobile()) $(".layers").open = false;

  /* ---------- feed ---------- */
  function feedRow(d) {
    var recent = (today - new Date(d.date + "T00:00:00Z")) / 864e5 < 365;
    return '<li><button type="button" class="row" data-id="' + esc(d.id) + '">' +
      '<span class="t num">' + fmtWat(d.wat) + '</span><span class="s">' + esc(d.site) + '</span>' +
      '<span class="b b-' + d.pass.toLowerCase() + '">' + d.pass + '</span>' +
      '<span class="f num' + (recent ? " hot" : "") + '">' + d.frp.toFixed(1) + "</span></button></li>";
  }
  function renderFeed(list) {
    $("#logcount").textContent = list.length;
    $("#feed").innerHTML = list.length ? list.slice(0, 300).map(feedRow).join("") :
      '<li class="empty">No detections match the current range and layers.</li>';
  }
  $("#feed").addEventListener("click", function (ev) {
    var b = ev.target.closest(".row"); if (!b || !map) return;
    var m = markers[b.dataset.id]; if (!m) return;
    map.setView(m.getLatLng(), Math.max(map.getZoom(), 15));
    m.openPopup();
    if (isMobile()) sheet(false);
  });

  /* ---------- popup ---------- */
  function popup(d) {
    var ll = d.lat.toFixed(5) + ", " + d.lon.toFixed(5);
    return '<div class="pop"><h3>' + esc(d.site) + "</h3><table>" +
      "<tr><th>WAT</th><td>" + fmtWat(d.wat) + "</td></tr>" +
      "<tr><th>UTC</th><td>" + d.utc.replace("T", " ").replace("Z", "") + "</td></tr>" +
      "<tr><th>Overpass</th><td>" + d.pass + (d.pass === "Night" ? " (~02:00)" : " (~13:00–15:00)") + "</td></tr>" +
      "<tr><th>Zone</th><td>" + esc(d.zone) + "</td></tr>" +
      "<tr><th>Satellite</th><td>" + esc(d.sat) + "</td></tr>" +
      "<tr><th>Confidence</th><td>" + esc(d.conf) + "</td></tr>" +
      "<tr><th>FRP</th><td>" + d.frp.toFixed(2) + " MW</td></tr>" +
      "<tr><th>Lat, lon</th><td>" + ll + "</td></tr></table>" +
      '<div class="acts"><button type="button" class="btn copy" data-ll="' + ll + '">Copy coordinates</button>' +
      '<a class="btn" target="_blank" rel="noopener" href="https://www.openstreetmap.org/?mlat=' + d.lat + "&mlon=" + d.lon +
      "#map=17/" + d.lat + "/" + d.lon + '">Open in OSM</a></div></div>';
  }
  document.addEventListener("click", function (ev) {
    var b = ev.target.closest(".copy"); if (!b) return;
    var txt = b.dataset.ll, done = function () { b.textContent = "Copied"; setTimeout(function () { b.textContent = "Copy coordinates"; }, 1500); };
    if (navigator.clipboard) navigator.clipboard.writeText(txt).then(done, function () { window.prompt("Coordinates", txt); });
    else window.prompt("Coordinates", txt);
  });

  /* ---------- site drawer ---------- */
  function bars(series) {
    var mx = Math.max.apply(null, [1].concat(series.map(function (s) { return s[1]; })));
    return '<div class="bars">' + series.map(function (s) {
      return '<i class="' + (s[1] ? "" : "z") + '" style="height:' + (s[1] ? Math.max(6, s[1] / mx * 100) : 2) + '%" title="' +
        esc(s[0]) + ": " + s[1] + ' fire days"></i>';
    }).join("") + '</div><div class="axis"><span>' + esc(series[0][0]) + "</span><span>" + esc(series[series.length - 1][0]) + "</span></div>";
  }
  function openSite(id) {
    var s = data.sum.sites.filter(function (x) { return x.id === id; })[0]; if (!s) return;
    var dr = $("#drawer"), html = '<button type="button" class="btn back">← Back</button>';
    html += "<h2>" + esc(s.name) + '</h2><p class="sub">' + esc(s.area) + (s.monitoring === "active" ? " · monitored" : " · planned, not monitored") + "</p>";
    var cls = s.status === "Not verified" ? "b-unv" : s.status === "Closed" ? "b-closed" : "b-ok";
    html += '<p class="statusline"><span class="badge ' + cls + '">' + esc(s.status) + "</span>" +
      (s.status_as_of ? '<span class="num">as of ' + esc(s.status_as_of) + "</span>" : "") +
      (s.status_source ? '<a href="' + esc(s.status_source) + '" target="_blank" rel="noopener">source</a>' : "") + "</p>";
    if (s.status_note) html += '<p class="note">' + esc(s.status_note) + (s.status_note_source ? ' <a href="' + esc(s.status_note_source) + '" target="_blank" rel="noopener">Source</a>.' : "") + "</p>";
    if (s.note) html += '<p class="note">' + esc(s.note) + "</p>";
    if (s.monitoring === "active") {
      html += '<div class="figrow"><div><b>' + s.fire_days + "</b><span>Fire days, all</span></div><div><b>" + s.fire_days_12m +
        "</b><span>Last 12 mo</span></div><div><b>" + s.fire_days_30d + "</b><span>Last 30 d</span></div></div>";
      var tot = s.night + s.day || 1;
      html += '<dl class="kv"><dt>Last detection</dt><dd class="num">' + esc(s.last || "None") + "</dd>" +
        "<dt>Night / day</dt><dd><span class=\"num\">" + s.night + " night · " + s.day + ' day</span><div class="split" aria-hidden="true"><i class="n" style="width:' +
        (s.night / tot * 100) + '%"></i><i class="d" style="width:' + (s.day / tot * 100) + '%"></i></div></dd>' +
        "<dt>Zone</dt><dd class=\"num\">" + (s.boundary_source.indexOf("approximate") === 0 ? "Approximate boundary only" : s.inside + " inside polygon · " + s.buffer + " buffer") + "</dd>" +
        "<dt>Centre</dt><dd><span class=\"num\">" + s.centre[0].toFixed(5) + ", " + s.centre[1].toFixed(5) + '</span><div class="acts" style="display:flex;gap:6px;margin-top:4px">' +
        '<button type="button" class="btn copy" data-ll="' + s.centre[0].toFixed(5) + ", " + s.centre[1].toFixed(5) + '">Copy coordinates</button>' +
        '<a class="btn" target="_blank" rel="noopener" href="https://www.openstreetmap.org/?mlat=' + s.centre[0] + "&mlon=" + s.centre[1] + "#map=16/" + s.centre[0] + "/" + s.centre[1] + '">Open in OSM</a></div></dd>' +
        "<dt>Boundary</dt><dd>" + esc(s.boundary_source) + "</dd>" +
        '<dt>Data</dt><dd><a class="btn" href="' + esc(s.csv) + '" download>Download ' + esc(s.csv) + "</a></dd></dl>";
      html += '<div class="chart"><h3>Fire days per month, last 12 months</h3>' + bars(s.monthly) +
        "<h3>Fire days per year</h3>" + bars(s.yearly) + "</div>";
      var mine = data.det.filter(function (d) { return d.sid === id; }).slice(0, 15);
      if (mine.length) html += '<div class="chart"><h3>Latest detections</h3></div><ol class="feed">' + mine.map(feedRow).join("") + "</ol>";
    } else {
      html += '<p class="note">No verified boundary yet, so this site is not monitored.</p>';
    }
    dr.innerHTML = html;
    if (history.replaceState) history.replaceState(null, "", "#site=" + id);
    $$(".panel").forEach(function (p) { p.hidden = p !== dr; });
    tabs.forEach(function (t) { t.setAttribute("aria-selected", t.id === "t-sites" ? "true" : "false"); });
    dr.hidden = false;
    $(".back", dr).addEventListener("click", function () { if (history.replaceState) history.replaceState(null, "", location.pathname); showTab("t-sites"); });
    $$(".row", dr).forEach(function (b) {
      b.addEventListener("click", function () { var m = markers[b.dataset.id]; if (m) { map.setView(m.getLatLng(), 16); m.openPopup(); if (isMobile()) sheet(false); } });
    });
    if (map && polyLayers[id]) map.fitBounds(polyLayers[id].getBounds().pad(.6));
    if (isMobile()) sheet(true);
    pane.scrollTop = 0;
    $("h2", dr).setAttribute("tabindex", "-1"); $("h2", dr).focus();
  }
  $("#sitelist").addEventListener("click", function (ev) { var b = ev.target.closest(".srow"); if (b) openSite(b.dataset.site); });

  /* ---------- apply filters ---------- */
  function apply() {
    var list = data.det.filter(visible);
    renderFeed(list);
    if (!map) return;
    var show = {}; list.forEach(function (d) { show[d.id] = true; });
    Object.keys(markers).forEach(function (id) {
      var on = !!show[id], m = markers[id];
      if (on && !map.hasLayer(m)) m.addTo(map);
      if (!on && map.hasLayer(m)) map.removeLayer(m);
    });
    state.poly ? polyLayer.addTo(map) : map.removeLayer(polyLayer);
    state.buffer ? bufLayer.addTo(map) : map.removeLayer(bufLayer);
  }

  /* ---------- load ---------- */
  Promise.all(["detections.json", "summary.json", "sites.geojson"].map(function (u) {
    return fetch(u).then(function (r) { if (!r.ok) throw new Error(u); return r.json(); });
  })).then(function (res) {
    data.det = res[0]; data.sum = res[1]; data.geo = res[2];
    today = new Date((data.sum.today || new Date().toISOString().slice(0, 10)) + "T00:00:00Z");
    if (!window.L) { apply(); return; }
    $("#map").innerHTML = "";
    map = L.map("map", { zoomControl: false, keyboard: true }).setView([6.55, 3.55], 10);
    L.control.zoom({ position: "bottomright" }).addTo(map);
    L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
      maxZoom: 19, subdomains: "abcd",
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> © <a href="https://carto.com/attributions">CARTO</a> · NASA FIRMS'
    }).addTo(map);

    polyLayer = L.featureGroup(); bufLayer = L.featureGroup();
    data.geo.features.forEach(function (f) {
      if (!f.geometry) return;
      var p = f.properties;
      if (p.kind === "buffer") {
        L.geoJSON(f, { interactive: false, style: { color: INK, weight: 1, dashArray: "4 4", fill: false, opacity: .7 } }).addTo(bufLayer);
      } else {
        var approx = p.boundary_source.indexOf("approximate") === 0;
        var lyr = L.geoJSON(f, { style: { color: OLIVE, weight: 2, dashArray: approx ? "6 4" : null, fillColor: OLIVE, fillOpacity: .12 } })
          .bindTooltip(p.name, { permanent: true, direction: "top", className: "site-label" })
          .on("click", function () { openSite(p.id); });
        lyr.addTo(polyLayer); polyLayers[p.id] = lyr;
      }
    });
    data.det.slice().reverse().forEach(function (d) {
      var recent = (today - new Date(d.date + "T00:00:00Z")) / 864e5 < 365;
      var r = 4 + Math.min(7, Math.sqrt(Math.max(d.frp, .5)) * 1.5);
      markers[d.id] = L.circleMarker([d.lat, d.lon], recent
        ? { radius: r, color: "#fff", weight: 1, fillColor: FIRE, fillOpacity: .95 }
        : { radius: r, color: SLATE, weight: 1, fillColor: SLATE, fillOpacity: .35 })
        .bindPopup(popup(d), { maxWidth: 280 });
    });
    var b = polyLayer.getBounds();
    if (b.isValid()) map.fitBounds(b.pad(.15));
    apply();
    var h = location.hash.match(/site=([a-z0-9-]+)/); if (h) openSite(h[1]);
    window.addEventListener("resize", function () { map.invalidateSize(); });
  }).catch(function () {
    $("#map").innerHTML = '<p class="nomap">The map could not load. The incident log lists every detection.</p>';
  });
})();
