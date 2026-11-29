/* Spurgeon's Sermons: small enhancements; every page works without JavaScript. */
(function () {
  "use strict";
  var ROOT = document.documentElement.getAttribute("data-root") || "";
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var MONTHS_LONG = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

  function $(sel, el) { return (el || document).querySelector(sel); }
  function $$(sel, el) { return Array.prototype.slice.call((el || document).querySelectorAll(sel)); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function fmtDate(d, long) {
    if (!d) return "";
    var p = d.split("-");
    return (long ? MONTHS_LONG : MONTHS)[+p[1] - 1] + " " + (+p[2]) + ", " + p[0];
  }
  var catalogPromise = null;
  function catalog() {
    if (!catalogPromise) catalogPromise = fetch(ROOT + "data/catalog.json").then(function (r) { return r.json(); });
    return catalogPromise;
  }
  function sermonUrl(s) { return ROOT + "sermons/" + s.i + "/"; }

  /* ---------- tooltips for chart marks ---------- */
  var tip = null;
  function showTip(el, x, y) {
    if (!tip) { tip = document.createElement("div"); tip.className = "tip"; tip.setAttribute("role", "tooltip"); document.body.appendChild(tip); }
    tip.innerHTML = el.getAttribute("data-tip");
    tip.style.display = "block";
    var w = tip.offsetWidth, h = tip.offsetHeight;
    var left = Math.min(window.innerWidth - w - 8, Math.max(8, x - w / 2));
    var top = y - h - 12; if (top < 8) top = y + 18;
    tip.style.left = left + "px"; tip.style.top = top + "px";
  }
  function hideTip() { if (tip) tip.style.display = "none"; }
  document.addEventListener("mouseover", function (e) {
    var el = e.target.closest && e.target.closest("[data-tip]");
    if (el) { var r = el.getBoundingClientRect(); showTip(el, r.left + r.width / 2, r.top); } else hideTip();
  });
  document.addEventListener("focusin", function (e) {
    var el = e.target.closest && e.target.closest("[data-tip]");
    if (el) { var r = el.getBoundingClientRect(); showTip(el, r.left + r.width / 2, r.top); } else hideTip();
  });
  window.addEventListener("scroll", hideTip, { passive: true });

  /* ---------- home page ---------- */
  function homePage() {
    var today = $("#today"), pick = $("#pick");
    if (!today && !pick) return;
    catalog().then(function (cat) {
      var now = new Date();
      var md = String(now.getMonth() + 1).padStart(2, "0") + "-" + String(now.getDate()).padStart(2, "0");
      if (today) {
        var hits = cat.filter(function (s) { return s.d && s.d.slice(5) === md; }).sort(function (a, b) { return a.d < b.d ? -1 : 1; });
        $("#today-date").textContent = MONTHS_LONG[now.getMonth()] + " " + now.getDate();
        today.innerHTML = hits.length ? hits.slice(0, 8).map(function (s) {
          return '<li><a class="t" href="' + sermonUrl(s) + '">' + esc(s.t) + '</a><div class="m">' + esc(s.d.slice(0, 4)) +
            (s.o ? " · " + esc(s.o) : "") + (s.r ? " · " + esc(s.r) : "") + " · " + esc(s.n) + "</div></li>";
        }).join("") + (hits.length > 8 ? '<li class="m">and ' + (hits.length - 8) + " more</li>" : "")
          : '<li class="m">No dated sermon was preached on this day of the year. Try the <a href="' + ROOT + 'sermons/">full list</a>.</li>';
      }
    });
    if (pick && window.DAILY && window.DAILY.length) {
      var now2 = new Date();
      var doy = Math.floor((Date.UTC(now2.getFullYear(), now2.getMonth(), now2.getDate()) - Date.UTC(now2.getFullYear(), 0, 0)) / 864e5);
      var d = window.DAILY[(doy - 1) % window.DAILY.length];
      var url = ROOT + "sermons/" + d[0] + "/";
      pick.innerHTML = '<p class="kicker">A sermon for today</p>' +
        '<h3 style="margin:.35rem 0 .2rem;font-size:1.45rem"><a href="' + url + '">' + esc(d[2]) + "</a></h3>" +
        '<p class="small muted" style="margin:0 0 10px">' + [d[1], "Volume " + d[6], d[4]].filter(Boolean).map(esc).join(" · ") + "</p>" +
        "<blockquote>" + esc(d[5]) + "</blockquote>" +
        '<p class="small" style="margin:0 0 12px">' + esc(d[3]) + "</p>" +
        '<a class="btn" href="' + url + '">Read this sermon</a>';
    }
    var strip = $("#qstrip");
    if (strip) fetch(ROOT + "data/quotes.json").then(function (r) { return r.json(); }).then(function (qs) {
      var now3 = new Date(), dd = Math.floor(Date.UTC(now3.getFullYear(), now3.getMonth(), now3.getDate()) / 864e5);
      var q = qs[(dd * 40503 + 7) % qs.length];
      strip.innerHTML = '<span class="qmark" aria-hidden="true">“</span><span class="qt">' + esc(q.t) + '</span><span class="qs">' + esc(q.n) +
        ", " + esc(q.l) + ' · <u>More quotations</u></span>';
      strip.hidden = false;
    }).catch(function () {});
    var rnd = $("#random");
    if (rnd) rnd.addEventListener("click", function (e) {
      e.preventDefault();
      catalog().then(function (cat) { location.href = sermonUrl(cat[Math.floor(Math.random() * cat.length)]); });
    });
  }

  /* ---------- sermon list page ---------- */
  function listPage() {
    var table = $("#sermon-table");
    if (!table) return;
    var tbody = $("tbody", table), countEl = $("#count");
    var q = $("#f-q"), fy = $("#f-year"), fv = $("#f-vol"), fo = $("#f-occ"), fb = $("#f-book");
    var sortKey = "v", sortDir = 1, all = [];
    var params = new URLSearchParams(location.search);
    function norm(s) { return String(s || "").toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").replace(/[’‘]/g, "'"); }
    function apply() {
      var words = norm(q.value).split(/\s+/).filter(Boolean), y = fy.value, v = fv.value, o = fo.value, b = fb.value;
      var rows = all.filter(function (s) {
        if (y && String(s.y || "") !== y) return false;
        if (v && String(s.v) !== v) return false;
        if (o && s.oc !== o) return false;
        if (b && s.b !== b) return false;
        if (words.length) {
          var hay = s._h || (s._h = norm(s.t + " " + s.n + " " + (s.r || "") + " " + (s.p || "") + " " + (s.d ? s.d.slice(0, 4) : "")));
          for (var i = 0; i < words.length; i++) if (hay.indexOf(words[i]) < 0) return false;
        }
        return true;
      });
      rows.sort(function (a, c) {
        var x, z;
        if (sortKey === "t") { x = norm(a.t).replace(/^["“'‘]|^(the|a|an) /g, ""); z = norm(c.t).replace(/^["“'‘]|^(the|a|an) /g, ""); }
        else if (sortKey === "d") { x = a.d || "9999"; z = c.d || "9999"; }
        else if (sortKey === "w") { x = a.w; z = c.w; }
        else if (sortKey === "r") { x = a.bo == null ? 999999 : a.bo; z = c.bo == null ? 999999 : c.bo; }
        else { x = a.k; z = c.k; }
        return (x < z ? -1 : x > z ? 1 : a.k - c.k) * sortDir;
      });
      countEl.textContent = rows.length.toLocaleString() + (rows.length === 1 ? " sermon" : " sermons");
      var html = [];
      for (var i = 0; i < rows.length; i++) {
        var s = rows[i];
        html.push('<tr><td class="no">' + esc(s.n.replace("No. ", "").replace("Nos. ", "")) + '</td><td class="ti"><a href="' + sermonUrl(s) + '">' + esc(s.t) +
          "</a>" + (s.p ? ' <span class="muted small">(' + esc(s.p) + ")</span>" : "") + '</td><td class="re">' + esc(s.r || "") +
          '</td><td class="da">' + (s.d ? fmtDate(s.d) : '<span class="muted">—</span>') + '</td><td class="no">' + s.v + "</td></tr>");
      }
      tbody.innerHTML = html.join("");
      var p = new URLSearchParams();
      if (q.value) p.set("q", q.value); if (y) p.set("year", y); if (v) p.set("vol", v); if (o) p.set("occ", o); if (b) p.set("book", b);
      history.replaceState(null, "", location.pathname + (p.toString() ? "?" + p : ""));
    }
    catalog().then(function (cat) {
      all = cat.map(function (s, k) { s.k = k; return s; });
      q.value = params.get("q") || ""; fy.value = params.get("year") || ""; fv.value = params.get("vol") || "";
      fo.value = params.get("occ") || ""; fb.value = params.get("book") || "";
      apply();
    });
    var t = null;
    q.addEventListener("input", function () { clearTimeout(t); t = setTimeout(apply, 120); });
    [fy, fv, fo, fb].forEach(function (el) { el.addEventListener("change", apply); });
    $("#f-clear").addEventListener("click", function () { q.value = ""; fy.value = ""; fv.value = ""; fo.value = ""; fb.value = ""; apply(); });
    $$("th button", table).forEach(function (btn) {
      btn.addEventListener("click", function () {
        var k = btn.getAttribute("data-k");
        if (sortKey === k) sortDir = -sortDir; else { sortKey = k; sortDir = k === "w" ? -1 : 1; }
        $$("th button", table).forEach(function (b) { b.removeAttribute("aria-sort"); b.textContent = b.textContent.replace(/ [▲▼]$/, ""); });
        btn.setAttribute("aria-sort", sortDir > 0 ? "ascending" : "descending");
        btn.textContent += sortDir > 0 ? " ▲" : " ▼";
        apply();
      });
    });
  }

  /* ---------- sermon page ---------- */
  function sermonPage() {
    var body = $(".body");
    if (!body) return;
    // tabs between the sermon and its study guide
    var tabs = $$(".readtabs button");
    function show(which, noScroll) {
      tabs.forEach(function (b) { b.setAttribute("aria-selected", String(b.getAttribute("data-show") === which)); });
      $("#sermon-pane").hidden = which !== "sermon";
      if ($("#guide")) $("#guide").hidden = which !== "guide";
      if (!noScroll) $(".readtabs").scrollIntoView({ block: "start" });
    }
    tabs.forEach(function (b) {
      b.addEventListener("click", function () { show(b.getAttribute("data-show")); history.replaceState(null, "", b.getAttribute("data-show") === "guide" ? "#guide" : location.pathname + location.search); });
    });
    if (location.hash === "#guide" && $("#guide")) show("guide", true);
    // links from the guide (or anywhere) to a paragraph switch to the sermon and flash it
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest('a[href^="#p"]');
      if (!a) return;
      var p = document.getElementById(a.getAttribute("href").slice(1));
      if (!p) return;
      e.preventDefault();
      if (tabs.length) show("sermon", true);
      history.replaceState(null, "", a.getAttribute("href"));
      p.scrollIntoView({ block: "center" });
      p.classList.add("flash"); setTimeout(function () { p.classList.remove("flash"); }, 1600);
    });
    if (/^#p\d+$/.test(location.hash) && tabs.length) show("sermon", true);
    // text size
    var size = parseFloat(localStorage.getItem("readSize") || "0");
    function setSize(v) { size = Math.max(-2, Math.min(4, v)); document.documentElement.style.setProperty("--read-size", (1.16 + size * 0.08) + "rem"); localStorage.setItem("readSize", String(size)); }
    if (size) setSize(size);
    var smaller = $("#t-smaller"), bigger = $("#t-bigger"), printBtn = $("#t-print");
    if (smaller) smaller.addEventListener("click", function () { setSize(size - 1); });
    if (bigger) bigger.addEventListener("click", function () { setSize(size + 1); });
    if (printBtn) printBtn.addEventListener("click", function () { window.print(); });
    // outline: mark the division being read
    var links = $$(".toc a[href^='#p']");
    if (links.length && "IntersectionObserver" in window) {
      var targets = links.map(function (a) { return document.getElementById(a.getAttribute("href").slice(1)); });
      var io = new IntersectionObserver(function () {
        var best = -1;
        targets.forEach(function (t, i) { if (t && t.getBoundingClientRect().top < window.innerHeight * 0.35) best = i; });
        links.forEach(function (a, i) { a.classList.toggle("on", i === best); });
      }, { rootMargin: "0px 0px -60% 0px" });
      targets.forEach(function (t) { if (t) io.observe(t); });
    }
    // highlight words from a search result
    var hl = new URLSearchParams(location.search).get("highlight");
    if (hl) {
      import(ROOT + "pagefind/pagefind-highlight.js").then(function () {
        new window.PagefindHighlight({ highlightParam: "highlight", markOptions: { exclude: [".toc *", ".crumbs *", ".readtabs *", "#guide *"] } });
        setTimeout(function () { var m = $(".body mark"); if (m) m.scrollIntoView({ block: "center" }); }, 350);
      }).catch(function () {});
    }
  }

  /* ---------- on narrow screens, scroll the menu so the current page's tab is visible ---------- */
  var navOn = $(".tabs a.on"), nav = $(".tabs");
  if (navOn && nav && nav.scrollWidth > nav.clientWidth) nav.scrollLeft = Math.max(0, navOn.offsetLeft - 24);

  homePage();
  listPage();
  sermonPage();
})();
