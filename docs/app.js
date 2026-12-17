(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };

  /* ---- sortable tables ---- */
  document.querySelectorAll("table.sortable").forEach(function (t) {
    var ths = t.querySelectorAll("thead th");
    ths.forEach(function (th, col) {
      var label = th.textContent, b = document.createElement("button");
      b.type = "button"; b.textContent = label; th.textContent = ""; th.appendChild(b);
      th.setAttribute("aria-sort", "none");
      b.addEventListener("click", function () {
        var dir = th.getAttribute("aria-sort") === "ascending" ? "descending" : "ascending";
        ths.forEach(function (o) { o.setAttribute("aria-sort", "none"); });
        th.setAttribute("aria-sort", dir);
        var num = th.dataset.type === "num", rows = Array.prototype.slice.call(t.tBodies[0].rows);
        if (rows.length < 2) return;
        rows.sort(function (a, c) {
          var x = a.cells[col], y = c.cells[col];
          var kx = x.dataset.sort || x.textContent, ky = y.dataset.sort || y.textContent;
          var r = num ? parseFloat(kx) - parseFloat(ky) : String(kx).localeCompare(String(ky));
          return dir === "ascending" ? r : -r;
        });
        rows.forEach(function (r) { t.tBodies[0].appendChild(r); });
      });
    });
  });

  /* ---- activity range toggle ---- */
  var seg = $(".seg");
  if (seg) {
    seg.hidden = false;
    seg.querySelectorAll("button").forEach(function (b) {
      b.addEventListener("click", function () {
        seg.querySelectorAll("button").forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
        document.querySelectorAll(".logpanel").forEach(function (p) { p.hidden = p.dataset.view !== b.dataset.view; });
      });
    });
  }

  /* ---- map ---- */
  if (!window.L || !$("#map")) return;
  var VERMILION = "#C43B21", MOSS = "#3F5A43", INK = "#161614";
  var mapEl = $("#map");
  Promise.all([
    fetch("sites.geojson").then(function (r) { return r.json(); }),
    fetch("fires.json").then(function (r) { return r.json(); })
  ]).then(function (res) {
    var geo = res[0], fires = res[1];
    mapEl.innerHTML = "";
    var map = L.map(mapEl, { scrollWheelZoom: false, keyboard: true }).setView([6.58, 3.6], 10);
    L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
      maxZoom: 18, subdomains: "abcd",
      attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> © <a href="https://carto.com/attributions">CARTO</a>'
    }).addTo(map);

    var cutoff = new Date(Date.now() - 365 * 864e5).toISOString().slice(0, 10);
    var hotSites = {};
    fires.forEach(function (f) { if (f.date >= cutoff) hotSites[f.site] = true; });

    var boundaries = L.featureGroup().addTo(map), buffers = L.featureGroup();
    geo.features.forEach(function (f) {
      if (!f.geometry) return;
      var p = f.properties;
      if (p.kind === "buffer") {
        L.geoJSON(f, { style: { color: INK, weight: 1, dashArray: "4 4", fill: false, opacity: .6 }, interactive: false }).addTo(buffers);
      } else {
        var hot = hotSites[p.name];
        L.geoJSON(f, { style: { color: hot ? VERMILION : MOSS, weight: 2, fillColor: hot ? VERMILION : MOSS, fillOpacity: .12 } })
          .bindTooltip(p.name, { permanent: true, direction: "center", className: "site-label" })
          .bindPopup("<b>" + p.name + "</b><br>Boundary: " + p.boundary_source).addTo(boundaries);
      }
    });
    if (boundaries.getLayers().length) map.fitBounds(boundaries.getBounds().pad(.2));

    var recent = L.featureGroup().addTo(map), old = L.featureGroup().addTo(map);
    fires.forEach(function (f) {
      var isNew = f.date >= cutoff, r = 4 + Math.min(8, Math.sqrt(f.frp || 1) * 1.6);
      var m = L.circleMarker([f.lat, f.lon], isNew
        ? { radius: r, color: "#fff", weight: 1, fillColor: VERMILION, fillOpacity: .9 }
        : { radius: Math.max(3, r - 2), color: VERMILION, weight: 1, fill: false, opacity: .7 });
      m.bindPopup("<b>" + f.site + "</b><br>" + f.date + " " + String(f.time).padStart(4, "0").replace(/(\d\d)(\d\d)/, "$1:$2") +
        " UTC<br>" + (f.sat || "VIIRS") + ", intensity " + f.frp + " MW");
      (isNew ? recent : old).addLayer(m);
    });
    $("#t-buffer").addEventListener("change", function (e) { e.target.checked ? buffers.addTo(map) : map.removeLayer(buffers); });
    $("#t-all").addEventListener("change", function (e) { e.target.checked ? old.addTo(map) : map.removeLayer(old); });
  }).catch(function () {
    mapEl.innerHTML = '<p class="nomap">The map could not load. The tables below hold the same data.</p>';
  });
})();
