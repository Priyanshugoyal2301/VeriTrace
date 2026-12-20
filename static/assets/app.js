/* VeriTrace shared helpers: chrome, API, escaping, heat colour, reveal. */
(function () {
  "use strict";

  var NAV = [
    ["index.html", "Dashboard"], ["brain.html", "ProjectBrain"],
    ["specguard.html", "SpecGuard"], ["schedule.html", "Schedule"],
    ["supply.html", "Supply Chain"], ["commissioning.html", "Commissioning"],
    ["documents.html", "Documents"], ["audit.html", "Audit"],
    ["about.html", "About"]
  ];

  var LOGO = '<svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">' +
    '<rect x="2" y="2" width="30" height="30" rx="9" fill="#12263A"/>' +
    '<path d="M11 10.5 17 24 23 10.5" fill="none" stroke="#fff" stroke-width="3.2" ' +
    'stroke-linecap="round" stroke-linejoin="round"/>' +
    '<circle cx="23" cy="10.5" r="2.6" fill="#FDB022"/></svg>';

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
      var active = item[0] === page ? ' class="active" aria-current="page"' : "";
      return '<a href="' + item[0] + '"' + active + ">" + item[1] + "</a>";
    }).join("");
    var header = document.getElementById("site-nav");
    if (header) {
      header.innerHTML = '<div class="nav-inner">' +
        '<a class="logo" href="index.html">' + LOGO +
        '<span>VeriTrace<small>Catch the equipment that shouldn\'t ship</small></span></a>' +
        '<nav class="links" aria-label="Main">' + links + "</nav></div>";
    }
    var footer = document.getElementById("site-footer");
    if (footer) {
      footer.innerHTML = '<div class="wrap">' +
        "<div>VeriTrace checks vendor equipment against the spec book, " +
        "answers from your documents with citations, and records every " +
        "decision in a tamper-proof log.</div>" +
        "<div>Priyanshu Goyal, Team MahaDevs (ID 118), 3SVK Season 4. MIT licence.</div></div>";
    }
  }

  async function api(path, options) {
    var res;
    try {
      res = await fetch(path, options || {});
    } catch (e) {
      throw new Error("Could not reach the VeriTrace service. " +
        "Free instances sleep when idle, so give it a few seconds and retry.");
    }
    var data = null;
    try { data = await res.json(); } catch (e) { /* non-JSON */ }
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
    if (el) el.innerHTML = '<div class="banner bad">' +
      esc((err && err.message) || "Something went wrong.") + "</div>";
  }
  function pill(text, cls) {
    return '<span class="pill ' + esc(cls || text) + '">' + esc(text) + "</span>";
  }
  function truncHash(hash, n) {
    if (!hash) return "—";
    return hash.length > (n || 16) ? hash.slice(0, n || 16) + "…" : hash;
  }
  function evidenceLine(hash) {
    return '<p class="small muted" style="margin-top:16px">Recorded in the audit log as ' +
      '<code title="' + esc(hash || "") + '">' + esc(truncHash(hash, 24)) +
      '</code>. <a href="audit.html">See the audit chain</a></p>';
  }

  /* Heat colour: t in [0,1] -> blue, teal, amber, red. */
  function heatColor(t) {
    t = Math.max(0, Math.min(1, t));
    var stops = [[29, 95, 214], [14, 147, 132], [217, 119, 6], [217, 45, 32]];
    var seg = Math.min(2, Math.floor(t * 3));
    var f = t * 3 - seg;
    var a = stops[seg], b = stops[seg + 1];
    var c = a.map(function (v, i) { return Math.round(v + (b[i] - v) * f); });
    var alpha = 0.16 + 0.72 * t;
    return "rgba(" + c[0] + "," + c[1] + "," + c[2] + "," + alpha.toFixed(2) + ")";
  }

  function countUp(el, target) {
    if (!el || target == null) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      el.textContent = target; return;
    }
    var start = null;
    function frame(ts) {
      if (!start) start = ts;
      var p = Math.min(1, (ts - start) / 900);
      el.textContent = Math.round(target * (1 - Math.pow(1 - p, 3)));
      if (p < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function initReveal() {
    var els = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window) ||
        window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      els.forEach(function (e) { e.classList.add("in"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); }
      });
    }, { threshold: 0.12 });
    els.forEach(function (e) { io.observe(e); });
  }

  window.VT = {
    esc: esc, getJSON: getJSON, postJSON: postJSON, setLoading: setLoading,
    showError: showError, pill: pill, truncHash: truncHash,
    evidenceLine: evidenceLine, heatColor: heatColor, countUp: countUp
  };

  document.addEventListener("DOMContentLoaded", function () {
    renderChrome(); initReveal();
  });
})();
