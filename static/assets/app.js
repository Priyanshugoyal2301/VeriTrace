/* VeriTrace shared frontend helpers: nav, footer, API, escaping. */
(function () {
  "use strict";

  var NAV = [
    ["index.html", "Dashboard"],
    ["brain.html", "ProjectBrain"],
    ["specguard.html", "SpecGuard"],
    ["schedule.html", "Schedule"],
    ["supply.html", "Supply Chain"],
    ["commissioning.html", "Commissioning"],
    ["documents.html", "Documents"],
    ["audit.html", "Audit"],
    ["about.html", "About"]
  ];

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function currentPage() {
    var path = window.location.pathname.split("/").pop();
    return path === "" ? "index.html" : path;
  }

  function renderChrome() {
    var page = currentPage();
    var links = NAV.map(function (item) {
      var active = item[0] === page ? ' class="active"' : "";
      return '<a href="' + item[0] + '"' + active + ">" + item[1] + "</a>";
    }).join("");
    var header = document.getElementById("site-nav");
    if (header) {
      header.innerHTML =
        '<div class="nav-inner">' +
        '<a class="logo" href="index.html">Veri<span>Trace</span>' +
        "<small>Auditable multi-agent retrieval</small></a>" +
        '<nav class="links">' + links + "</nav></div>";
    }
    var footer = document.getElementById("site-footer");
    if (footer) {
      footer.innerHTML =
        '<div class="wrap"><div>VeriTrace — auditable multi-agent retrieval ' +
        "for infrastructure decisions.</div>" +
        "<div>Priyanshu Goyal · Team MahaDevs (ID 118) · 3SVK Season 4 · MIT</div></div>";
    }
  }

  function friendlyError(err) {
    if (err && err.message) return err.message;
    return "Something went wrong. Is the VeriTrace service running?";
  }

  async function api(path, options) {
    var res;
    try {
      res = await fetch(path, options || {});
    } catch (e) {
      throw new Error("Could not reach the VeriTrace service. " +
        "Check the deployment is awake (free instances sleep when idle) and retry.");
    }
    var data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON body */ }
    if (!res.ok) {
      throw new Error((data && data.error) ||
        ("Request failed with status " + res.status + "."));
    }
    return data;
  }

  function getJSON(path) { return api(path); }

  function postJSON(path, body) {
    return api(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body)
    });
  }

  function setLoading(el, label) {
    if (el) el.innerHTML = '<span class="spinner"></span>' + esc(label || "Working…");
  }

  function showError(el, err) {
    if (el) el.innerHTML = '<div class="banner bad">⚠ ' + esc(friendlyError(err)) + "</div>";
  }

  function pill(text, cls) {
    return '<span class="pill ' + esc(cls || text) + '">' + esc(text) + "</span>";
  }

  function truncHash(hash, n) {
    if (!hash) return "—";
    return hash.length > (n || 16) ? hash.slice(0, n || 16) + "…" : hash;
  }

  function evidenceLine(hash) {
    return '<p class="small muted" style="margin-top:14px">Audit evidence ' +
      '<code title="' + esc(hash || "") + '">' + esc(truncHash(hash, 24)) +
      '</code> · <a href="audit.html">view audit chain</a></p>';
  }

  window.VT = {
    esc: esc, getJSON: getJSON, postJSON: postJSON,
    setLoading: setLoading, showError: showError, pill: pill,
    truncHash: truncHash, evidenceLine: evidenceLine
  };

  document.addEventListener("DOMContentLoaded", renderChrome);
})();
